/**
 * EL ENCERADO DIAGNÓSTICO (`?pantalla=encerado`): dientes de biblioteca sobre la arcada, para mostrar la forma propuesta
 * antes de tallar e imprimir el modelo de la llave del mock-up.
 *
 * 1. La arcada (y el antagonista, para ver si se mete), del caso.
 * 2. Elegir la pieza y hacer clic en su cara incisal u oclusal: el Motor pone la de biblioteca ahí (`encerado`
 *    «colocar»). Con la simetría prendida pone también el contralateral, por el espejo REGISTRADO de la arcada.
 * 3. Moverla en sus ejes (vestibular, mesial, oclusal), girarla y escalarla. Con simetría el contralateral se mueve
 *    reflejado; en cadena, todas.
 * 4. Medir: lo que agrega cada pieza sobre el escaneo, si se mete en el antagonista, y los STL.
 *
 * La pantalla no decide nada: muestra lo que devuelve el Motor, avisos incluidos.
 */
import { useEffect, useMemo, useState } from 'react';
import { VolverAlDiseno } from '../navegacion/pantallas';
import { archivoDelMotor, pedir, subirAlMotor, type Biblioteca, type Catalogo, type Encerado, type MallaAbierta, type Maryland, type ModeloImprimible, type PiezaCaso } from '../../motor';
import { CasoCAD } from '../diseno/CasoCAD';
import { LienzoCAD } from '../diseno/LienzoCAD';
import { BotonGuia, GuiaTrabajo, useGuiaAbierta } from '../tour/GuiaTrabajo';
import { LECCIONES_ENCERADO, pasoEncerado, type ProgresoEncerado } from '../tour/leccionesEncerado';

const SUPERIORES = [17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27];
const INFERIORES = [47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37];
const archivo = (p: PiezaCaso) => p.ruta.split('/').pop() ?? p.ruta;
const esMalla = (p: PiezaCaso) => /\.(stl|ply|obj)$/i.test(p.ruta);
const mm = (x: number | null | undefined, d = 2) => (x == null ? '—' : `${x.toFixed(d).replace('.', ',')} mm`);

export function PantallaEncerado() {
    const [carpeta, setCarpeta] = useState(() => localStorage.getItem('cad.carpeta') ?? '');
    const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
    const [errorCaso, setErrorCaso] = useState<string | null>(null);
    const [leyendo, setLeyendo] = useState(false);
    const [subiendo, setSubiendo] = useState<string | null>(null);
    const [casoSubido, setCasoSubido] = useState<string | null>(null);
    const [arcada, setArcada] = useState<{ pieza: PiezaCaso; malla: MallaAbierta } | null>(null);
    const [antagonista, setAntagonista] = useState<MallaAbierta | null>(null);
    const [rutaAntagonista, setRutaAntagonista] = useState('');
    const [fdi, setFdi] = useState(11);
    const [colocando, setColocando] = useState(false);
    const [marcandoLM, setMarcandoLM] = useState(false);
    const [simetria, setSimetria] = useState(true);
    const [cadena, setCadena] = useState(false);
    const [paso, setPaso] = useState('0,2');
    // el pincel: con uno elegido, el clic cae sobre la pieza (no sobre el escaneo) y le da un toque
    const [pincel, setPincel] = useState<'agregar' | 'quitar' | 'alisar' | null>(null);
    const [radio, setRadio] = useState('2');
    const [fuerza, setFuerza] = useState('0,2');
    const [encerado, setEncerado] = useState<Encerado | null>(null);
    const [ocupado, setOcupado] = useState<string | null>(null);
    const [aviso, setAviso] = useState<string[]>([]);
    // el modelo con el encerado unido (para la llave del mock-up): la base, tipeada y con su fuente, como en el del caso
    const [base, setBase] = useState({ total: '', minima: '', fuente: '' });
    const [modelo, setModelo] = useState<ModeloImprimible | null>(null);

    const piezas = useMemo(() => (catalogo ? [...catalogo.identificadas, ...catalogo.sin_identificar] : []), [catalogo]);
    const puestas = encerado?.piezas ?? [];
    // las formas de la biblioteca (el mismo manifiesto que lee el Motor); la forma es del encerado entero
    const [formas, setFormas] = useState<NonNullable<Biblioteca['formas']>>([]);
    const [forma, setForma] = useState('');
    // el puente adhesivo: el póntico es una pieza del encerado; cada ala, sobre un clic en la cara lingual de un vecino
    // (una o dos alas); el conector por área (círculo) o por alto × ancho (elipse, como lo dan los fabricantes)
    const [my, setMy] = useState({ pontico: 0, radio: '', espesor: '', cemento: '', fuenteAla: '', area: '', alto: '', ancho: '', fuenteCon: '', base: '', fuenteBase: '' });
    const [conectorPor, setConectorPor] = useState<'area' | 'alto_ancho'>('area');
    const [clicsAla, setClicsAla] = useState<[number, number, number][]>([]);
    /** Qué ala se está marcando (0 o 1), o null. */
    const [marcandoAla, setMarcandoAla] = useState<number | null>(null);
    /** El contorno de cada ala DIBUJADO A MANO (clic por clic sobre el diente): si está, el ala es lo de adentro, con lo
     * tallado que llegue al borde; si no, la extensión desde el clic. */
    const [contornosAla, setContornosAla] = useState<([number, number, number][] | null)[]>([]);
    const [dibujandoAla, setDibujandoAla] = useState<number | null>(null);
    const [maryland, setMaryland] = useState<Maryland | null>(null);
    useEffect(() => {
        fetch('/coronas/coronas.json').then((r) => (r.ok ? r.json() : Promise.reject()))
            .then((b: Biblioteca) => setFormas(b.formas ?? []), () => setFormas([]));
    }, []);
    const [guia, setGuia] = useGuiaAbierta('encerado');
    const progresoGuia: ProgresoEncerado = {
        archivos: piezas.length > 0, arcada: !!arcada, antagonista: !!antagonista, piezas: puestas.length,
        medido: !!encerado?.medidas, modelo: !!modelo, modeloAprueba: !!modelo?.aprueba, maryland: !!maryland, marylandAprueba: !!maryland?.aprueba,
    };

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
    const abrirArcada = async (p: PiezaCaso) => {
        setOcupado('Abriendo la arcada…');
        const r = await pedir<MallaAbierta>('abrir_malla', { ruta: p.ruta });
        setOcupado(null);
        if (!r.ok) { setErrorCaso(r.error); return; }
        setArcada({ pieza: p, malla: r.resultado }); setEncerado(null); setAviso([]);
    };
    const modeloConEncerado = async () => {
        if (!arcada) return;
        const num = (t: string) => Number(t.replace(',', '.'));
        setOcupado('Armando el modelo con el encerado (unos segundos)…'); setModelo(null);
        const r = await pedir<ModeloImprimible>('modelo', { malla: arcada.malla.malla, encerado: true, ...(antagonista ? { antagonista: antagonista.malla } : {}),
            altura_total_mm: num(base.total), altura_minima_base_mm: num(base.minima), fuente: base.fuente });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setModelo(r.resultado);
    };
    const abrirAntagonista = async (ruta: string) => {
        setRutaAntagonista(ruta);
        if (!ruta) { setAntagonista(null); return; }
        setOcupado('Abriendo el antagonista…');
        const r = await pedir<MallaAbierta>('abrir_malla', { ruta });
        setOcupado(null);
        if (r.ok) setAntagonista(r.resultado); else { setAviso([r.error]); setRutaAntagonista(''); setAntagonista(null); }
    };

    const armarMaryland = async () => {
        if (!arcada || !clicsAla.length) return;
        const n = (t: string) => Number(t.replace(',', '.'));
        setOcupado('Armando el puente adhesivo: ala, conector y póntico (medio minuto)…'); setMaryland(null);
        const r = await pedir<Maryland>('maryland', {
            malla: arcada.malla.malla, pontico: my.pontico || puestas[0]?.fdi, clic: clicsAla.length === 1 ? clicsAla[0] : clicsAla,
            ala: { radio_mm: n(my.radio), espesor_mm: n(my.espesor), cemento_mm: n(my.cemento), fuente: my.fuenteAla },
            conector: conectorPor === 'area' ? { area_mm2: n(my.area), fuente: my.fuenteCon }
                : { alto_mm: n(my.alto), ancho_mm: n(my.ancho), fuente: my.fuenteCon },
            base_encia: my.base.trim() ? { separacion_mm: n(my.base), fuente: my.fuenteBase } : null,
            ...(contornosAla.some((k) => (k?.length ?? 0) >= 3)
                ? { contornos: clicsAla.map((_, i) => ((contornosAla[i]?.length ?? 0) >= 3 ? contornosAla[i] : null)) } : {}),
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setMaryland(r.resultado);
    };
    const encerar = async (args: Record<string, unknown>, que: string) => {
        if (!arcada) return;
        setOcupado(que);
        const r = await pedir<Encerado>('encerado', { malla: arcada.malla.malla, simetria, cadena, ...args });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.aprueba || args.accion === 'medir') { setEncerado(r.resultado); setForma(r.resultado.forma ?? ''); }
    };
    const colocar = (p: [number, number, number]) => {
        setColocando(false);
        void encerar({ accion: 'colocar', fdi, punto: p, ...(forma ? { forma } : {}) },
            simetria ? 'Colocando la pieza y su contralateral (la primera vez registra el espejo de la arcada: unos segundos)…' : 'Colocando la pieza…');
    };
    const d = () => Number(paso.replace(',', '.')) || 0;
    const num = (t: string) => Number(t.replace(',', '.')) || 0;
    const tocar = (p: [number, number, number]) =>
        void encerar({ accion: 'esculpir', fdi, punto: p, modo: pincel, radio_mm: num(radio), fuerza_mm: num(fuerza) },
            simetria ? 'Esculpiendo la pieza y su contralateral…' : 'Esculpiendo…');
    const mover = (args: { traslado_mm?: number[]; giro_grados?: number; escala?: number }) =>
        void encerar({ accion: 'mover', fdi, ...args }, 'Moviendo…');

    return (
        <div className="h-screen flex bg-app text-ink text-[13px]">
            <div className="w-[360px] shrink-0 p-4 space-y-3 overflow-auto border-r border-line">
                <VolverAlDiseno actual="encerado" />
                <div className="flex items-center gap-2">
                    <div className="flex-1 font-extrabold text-[16px]">Encerado diagnóstico</div>
                    <BotonGuia abierta={guia} onClick={() => setGuia(!guia)} />
                </div>
                {!arcada && <div className="text-muted">Elegí la arcada que se encera.</div>}

                {arcada && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">1 · Arcada y antagonista</div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted truncate flex-1" title={arcada.pieza.ruta}>Arcada: {archivo(arcada.pieza)}</span>
                            <button onClick={() => { setArcada(null); setAntagonista(null); setRutaAntagonista(''); setEncerado(null); }}
                                    className="h-7 px-2 rounded-md border border-line">Cambiar</button>
                        </div>
                        <select id="encerado-antagonista" value={rutaAntagonista} onChange={(e) => void abrirAntagonista(e.target.value)}
                                className="w-full h-7 rounded-md bg-app border border-line px-1">
                            <option value="">Antagonista: ninguno</option>
                            {piezas.filter((p) => esMalla(p) && p.ruta !== arcada.pieza.ruta).map((p) => <option key={p.ruta} value={p.ruta}>{archivo(p)} · {p.etiqueta}</option>)}
                        </select>
                    </div>
                )}

                {arcada && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">2 · Poner piezas</div>
                        <div className="grid grid-cols-7 gap-1">
                            {[...SUPERIORES, ...INFERIORES].map((f) => {
                                const puesta = puestas.find((p) => p.fdi === f);
                                return (
                                    <button key={f} id={`encerado-fdi-${f}`} onClick={() => setFdi(f)} title={puesta ? puesta.origen : 'sin poner'}
                                            className={`h-7 rounded-md border tabular-nums ${fdi === f ? 'border-acento text-acento font-bold' : 'border-line'} ${puesta ? 'bg-acento/10' : ''}`}>{f}</button>
                                );
                            })}
                        </div>
                        <div className="text-muted text-[11px]">Arriba las superiores, abajo las inferiores: elegí las de la arcada que cargaste.</div>
                        {formas.length > 1 && (
                            <select id="encerado-forma" value={forma} onChange={(e) => setForma(e.target.value)} disabled={puestas.length > 0}
                                    title={puestas.length ? 'La forma es del encerado entero: para cambiarla, quitá las piezas.' : 'La misma pieza con otro contorno. Al lado, el 11 de cada forma: ancho mesiodistal × alto.'}
                                    className="w-full h-8 px-2 rounded-md border border-line bg-app disabled:opacity-60">
                                {formas.map((f, i) => (
                                    <option key={f.id} value={i === 0 ? '' : f.id}>
                                        {f.nombre} · 11: {f.incisivo_11_mm.mesiodistal.toFixed(1).replace('.', ',')} × {f.incisivo_11_mm.alto.toFixed(1).replace('.', ',')} mm
                                    </option>
                                ))}
                            </select>
                        )}
                        {/* la forma elegida, o la primera (su valor es ''): una biblioteca de una sola forma también muestra su crédito */}
                        {formas.find((f, i) => (forma ? f.id === forma : i === 0))?.credito && (
                            <div id="encerado-forma-credito" className="text-muted text-[11px]">{formas.find((f, i) => (forma ? f.id === forma : i === 0))!.credito}</div>
                        )}
                        <label className="flex items-center gap-1.5">
                            <input id="encerado-simetria" type="checkbox" checked={simetria} onChange={(e) => setSimetria(e.target.checked)} />
                            Simetría bilateral (el contralateral por el espejo de la arcada)
                        </label>
                        <button id="encerado-colocar" onClick={() => { setColocando(!colocando); setPincel(null); }} disabled={!!ocupado}
                                className={`w-full h-8 rounded-md font-bold disabled:opacity-50 ${colocando ? 'border border-acento text-acento' : 'bg-acento text-white'}`}>
                            {colocando ? 'Cancelar' : `Poner la ${fdi}: clic en su cara incisal u oclusal`}
                        </button>
                        {puestas.length > 0 && <div className="text-muted text-[11px]">Lo que queda adentro del diente no se ve: bajá la opacidad del escaneo en «Capas».</div>}
                        {puestas.some((p) => p.fdi === fdi) && (
                            <button onClick={() => void encerar({ accion: 'quitar', fdi }, 'Quitando…')} className="h-7 px-2 rounded-md border border-line">Quitar la {fdi}</button>
                        )}
                        {simetria && (
                            <button id="encerado-linea-media" disabled={!!ocupado} onClick={() => { setMarcandoLM(!marcandoLM); setColocando(false); }}
                                    title="Si la línea media de los dientes no es la de la arcada, un clic entre los centrales: el espejo pasa por ahí y los contralaterales se rehacen"
                                    className={`w-full h-7 px-2 rounded-md border disabled:opacity-40 ${marcandoLM ? 'border-acento text-acento font-bold' : 'border-line'}`}>
                                {marcandoLM ? 'Clic entre los dos centrales…' : 'Marcar la línea media'}
                            </button>
                        )}
                        <div className="flex gap-1.5 pt-1" title="Se guarda al lado de la arcada (encerado_dentalcore.json), atado a ese archivo: sobre otra arcada no se abre">
                            <button id="encerado-guardar" disabled={!!ocupado || puestas.length === 0}
                                    onClick={() => void encerar({ accion: 'guardar' }, 'Guardando…')}
                                    className="flex-1 h-7 px-2 rounded-md border border-line disabled:opacity-40">Guardar el encerado</button>
                            <button id="encerado-abrir" disabled={!!ocupado}
                                    onClick={() => void encerar({ accion: 'abrir', ruta: arcada.pieza.ruta.replace(/[^/]*$/, 'encerado_dentalcore.json') }, 'Abriendo…')}
                                    className="flex-1 h-7 px-2 rounded-md border border-line disabled:opacity-40">Abrir el guardado</button>
                        </div>
                    </div>
                )}

                {puestas.some((p) => p.fdi === fdi) && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">3 · Mover la {fdi}</div>
                        <label className="flex items-center gap-1.5">
                            <input id="encerado-cadena" type="checkbox" checked={cadena} onChange={(e) => setCadena(e.target.checked)} />
                            En cadena (todas juntas)
                        </label>
                        <div className="flex items-center gap-1.5">
                            <span className="text-muted flex-1">Paso</span>
                            <input id="encerado-paso" value={paso} onChange={(e) => setPaso(e.target.value)}
                                   className="w-16 h-7 rounded-md bg-app border border-line px-1.5 text-right tabular-nums" />
                            <span className="text-muted">mm · ° ×10 · % ×10</span>
                        </div>
                        {([['Vestibular', 0], ['Mesial', 1], ['Oclusal', 2]] as const).map(([et, k]) => (
                            <div key={et} className="flex items-center gap-1.5">
                                <span className="text-muted flex-1">{et}</span>
                                {[-1, 1].map((s) => (
                                    <button key={s} id={`encerado-${et.toLowerCase()}-${s > 0 ? 'mas' : 'menos'}`} disabled={!!ocupado}
                                            onClick={() => { const t = [0, 0, 0]; t[k] = s * d(); mover({ traslado_mm: t }); }}
                                            className="w-9 h-7 rounded-md border border-line disabled:opacity-40">{s > 0 ? '+' : '−'}</button>
                                ))}
                            </div>
                        ))}
                        <div className="flex items-center gap-1.5">
                            <span className="text-muted flex-1">Girar en su eje</span>
                            {[-1, 1].map((s) => (
                                <button key={s} disabled={!!ocupado} onClick={() => mover({ giro_grados: s * d() * 10 })}
                                        className="w-9 h-7 rounded-md border border-line disabled:opacity-40">{s > 0 ? '↻' : '↺'}</button>
                            ))}
                        </div>
                        <div className="flex items-center gap-1.5">
                            <span className="text-muted flex-1">Tamaño</span>
                            {[-1, 1].map((s) => (
                                <button key={s} disabled={!!ocupado} onClick={() => mover({ escala: 1 + s * d() / 10 })}
                                        className="w-9 h-7 rounded-md border border-line disabled:opacity-40">{s > 0 ? '+' : '−'}</button>
                            ))}
                        </div>
                        <div className="pt-1 space-y-1.5" title="Con un pincel elegido el clic cae sobre la pieza. Se mueve sólo la cara del lado del toque; con la simetría, el contralateral recibe el mismo toque reflejado">
                            <div className="flex items-center gap-1">
                                <span className="text-muted flex-1">Esculpir</span>
                                {(['agregar', 'quitar', 'alisar'] as const).map((m) => (
                                    <button key={m} id={`encerado-pincel-${m}`} disabled={!!ocupado}
                                            onClick={() => { setPincel(pincel === m ? null : m); setColocando(false); setMarcandoLM(false); }}
                                            className={`h-7 px-2 rounded-md border capitalize disabled:opacity-40 ${pincel === m ? 'border-acento text-acento font-bold' : 'border-line'}`}>{m}</button>
                                ))}
                            </div>
                            {pincel && (
                                <div className="flex items-center gap-1.5">
                                    <span className="text-muted">Radio</span>
                                    <input id="encerado-radio" value={radio} onChange={(e) => setRadio(e.target.value)}
                                           className="w-12 h-7 rounded-md bg-app border border-line px-1.5 text-right tabular-nums" />
                                    <span className="text-muted">mm · {pincel === 'alisar' ? 'cuánto' : 'fuerza'}</span>
                                    <input id="encerado-fuerza" value={fuerza} onChange={(e) => setFuerza(e.target.value)}
                                           className="w-12 h-7 rounded-md bg-app border border-line px-1.5 text-right tabular-nums" />
                                    <span className="text-muted">{pincel === 'alisar' ? '0–1' : 'mm'}</span>
                                </div>
                            )}
                            {pincel && <div className="text-muted text-[11px]">Clic sobre la {fdi}: cada clic es un toque.</div>}
                        </div>
                    </div>
                )}

                {puestas.length > 0 && (
                    <button id="encerado-medir" disabled={!!ocupado}
                            onClick={() => void encerar({ accion: 'medir', antagonista: antagonista?.malla }, 'Midiendo…')}
                            className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">4 · Medir y exportar</button>
                )}

                {ocupado && <div className="text-muted">{ocupado}</div>}
                {aviso.length > 0 && (
                    <div id="encerado-avisos" className="p-2 rounded-md border border-amber-500">
                        {aviso.map((a) => <div key={a} className="text-[12px] mt-1">· {a}</div>)}
                    </div>
                )}
                {encerado?.medidas && (
                    <div id="encerado-medidas" className="p-3 rounded-xl bg-surface border border-line space-y-1 tabular-nums">
                        <div className="font-bold">Medido sobre la malla</div>
                        {Object.entries(encerado.medidas).map(([f, m]) => (
                            <div key={f}>
                                <span className="font-semibold">{f}</span> ({m.origen}): agrega hasta {mm(m.agrega_max_mm)}
                                {m.penetra_antagonista_mm != null && <> · antagonista {m.penetra_antagonista_mm > 0 ? `se mete ${mm(m.penetra_antagonista_mm)}` : 'no se mete'}</>}
                                {!m.estanca && <span className="text-aviso"> · NO estanca</span>}
                                {encerado.stl?.[f] && <> · <a href={archivoDelMotor(encerado.stl[f])} download className="text-acento font-bold">STL</a></>}
                            </div>
                        ))}
                        {encerado.contactos?.map((c) => (
                            <div key={c.piezas.join('-')} className="encerado-contacto">
                                <span className="font-semibold">{c.piezas[0]}–{c.piezas[1]}</span>: {c.se_pisan_mm > 0
                                    ? <span className="text-aviso">se pisan {mm(c.se_pisan_mm)}</span>
                                    : `tronera de ${mm(c.tronera_mm)}`}
                            </div>
                        ))}
                        {encerado.stl?.todas && <a id="encerado-stl" href={archivoDelMotor(encerado.stl.todas)} download className="inline-block mt-1 text-acento font-bold">Todas en un STL</a>}
                        <div className="text-muted text-[11px]">Medido por Motor/encerado.py.</div>
                    </div>
                )}
                {arcada && encerado && encerado.piezas.length > 0 && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">5 · Modelo con el encerado</div>
                        <div className="text-muted">Para imprimir la llave del mock-up: las piezas unidas al modelo. Va a otro archivo; el modelo del caso no cambia.</div>
                        {([['total', 'Altura total', 'de la base a lo más alto del escaneo'], ['minima', 'Base mínima', 'lo mínimo que tiene que quedar de base']] as const).map(([k, et, ayuda]) => (
                            <div key={k} className="flex gap-1.5 items-center" title={ayuda}>
                                <span className="text-muted flex-1">{et}</span>
                                <input id={`encerado-modelo-${k}`} value={base[k]} placeholder="mm"
                                       onChange={(e) => { setBase((b) => ({ ...b, [k]: e.target.value })); setModelo(null); }}
                                       className="w-20 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                <span className="text-muted">mm</span>
                            </div>
                        ))}
                        <input id="encerado-modelo-fuente" value={base.fuente} placeholder="Fuente (impresora, laboratorio…)"
                               onChange={(e) => { setBase((b) => ({ ...b, fuente: e.target.value })); setModelo(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        <button id="encerado-modelo" disabled={!!ocupado || !base.total.trim() || !base.minima.trim() || !base.fuente.trim()}
                                onClick={() => void modeloConEncerado()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Armar el modelo</button>
                        {modelo && (
                            <div id="encerado-modelo-resultado" className="text-[12px] space-y-0.5 tabular-nums">
                                <div className="font-semibold">{modelo.aprueba ? 'El modelo aprueba' : 'El modelo NO aprueba'}</div>
                                {modelo.avisos.map((t) => <div key={t}>· {t}</div>)}
                                {modelo.info?.agregados_mm3 && <div>Suma cada pieza: {Object.entries(modelo.info.agregados_mm3).map(([f, v]) => `${f} ${v.toFixed(0)} mm³`).join(' · ')}</div>}
                                {modelo.info?.altura_final_mm != null && <div>Alto final: {mm(modelo.info.altura_final_mm, 1)}</div>}
                                {modelo.stl && <a id="encerado-modelo-stl" href={archivoDelMotor(modelo.stl)} download className="text-acento font-bold">Descargar STL</a>}
                            </div>
                        )}
                    </div>
                )}
                {arcada && puestas.length > 0 && (
                    <div id="encerado-maryland" className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">6 · Puente adhesivo (Maryland)</div>
                        <div className="text-muted">Una pieza del encerado hace de póntico y se pega con un ala a la cara lingual o palatina del vecino, sin tallarlo.</div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted flex-1">Póntico</span>
                            <select id="maryland-pontico" value={my.pontico || puestas[0]?.fdi} onChange={(e) => { setMy((m) => ({ ...m, pontico: Number(e.target.value) })); setMaryland(null); }}
                                    className="h-7 rounded-md bg-app border border-line px-1.5">
                                {puestas.map((p) => <option key={p.fdi} value={p.fdi}>{p.fdi}</option>)}
                            </select>
                        </div>
                        <button id="maryland-marcar" disabled={!!ocupado} onClick={() => { setMarcandoAla(marcandoAla === 0 ? null : 0); setColocando(false); setPincel(null); setMarcandoLM(false); }}
                                className={`w-full h-7 rounded-md border ${marcandoAla === 0 ? 'border-acento text-acento font-bold' : 'border-line'}`}>
                            {marcandoAla === 0 ? 'Clic en la cara lingual del vecino…' : clicsAla[0] ? 'Ala marcada · volver a marcar' : 'Marcar dónde va el ala'}
                        </button>
                        <div className="flex gap-1.5">
                            <button id="maryland-marcar-segunda" disabled={!!ocupado || !clicsAla[0]}
                                    onClick={() => { setMarcandoAla(marcandoAla === 1 ? null : 1); setColocando(false); setPincel(null); setMarcandoLM(false); }}
                                    title="Dos retenedores: un ala en cada vecino del póntico"
                                    className={`flex-1 h-7 rounded-md border disabled:opacity-50 ${marcandoAla === 1 ? 'border-acento text-acento font-bold' : 'border-line'}`}>
                                {marcandoAla === 1 ? 'Clic en el otro vecino…' : clicsAla[1] ? 'Segunda ala marcada · volver a marcar' : 'Sumar un ala en el otro vecino'}
                            </button>
                            {clicsAla[1] && (
                                <button id="maryland-quitar-segunda" onClick={() => { setClicsAla((c) => c.slice(0, 1)); setMaryland(null); }}
                                        className="px-2 h-7 rounded-md border border-line">Quitar</button>
                            )}
                        </div>
                        <div id="maryland-contornos" className="space-y-1">
                            {clicsAla.map((_, i) => (
                                <div key={i} className="flex gap-1.5 items-center">
                                    <button id={`maryland-contorno-${i}`} disabled={!!ocupado}
                                            onClick={() => { if (dibujandoAla === i) { setDibujandoAla(null); return; } setDibujandoAla(i); setContornosAla((c) => { const n = [...c]; n[i] = []; return n; }); setMarcandoAla(null); setColocando(false); setPincel(null); setMarcandoLM(false); setMaryland(null); }}
                                            title="Clic por clic alrededor de donde va el ala; lo tallado que llegue al borde entra entero"
                                            className={`flex-1 h-7 rounded-md border disabled:opacity-50 ${dibujandoAla === i ? 'border-acento text-acento font-bold' : 'border-line'}`}>
                                        {dibujandoAla === i ? `Dibujando (${contornosAla[i]?.length ?? 0} puntos) · Listo`
                                            : (contornosAla[i]?.length ?? 0) >= 3 ? `Contorno ${clicsAla.length > 1 ? `del ala ${i + 1} ` : ''}dibujado · volver a dibujar`
                                            : `Dibujar el contorno${clicsAla.length > 1 ? ` del ala ${i + 1}` : ' del ala'} (opcional)`}
                                    </button>
                                    {(contornosAla[i]?.length ?? 0) > 0 && dibujandoAla !== i && (
                                        <button onClick={() => { setContornosAla((c) => { const n = [...c]; n[i] = null; return n; }); setMaryland(null); }}
                                                className="px-2 h-7 rounded-md border border-line">Borrar</button>
                                    )}
                                </div>
                            ))}
                        </div>
                        {([['radio', 'Extensión del ala', 'mm desde el clic'], ['espesor', 'Espesor del ala', 'mm'], ['cemento', 'Cemento', 'mm']] as const).map(([k, et, u]) => (
                            <div key={k} className="flex gap-1.5 items-center">
                                <span className="text-muted flex-1">{et}</span>
                                <input id={`maryland-${k}`} value={my[k]} onChange={(e) => { setMy((m) => ({ ...m, [k]: e.target.value })); setMaryland(null); }}
                                       className="w-16 h-7 rounded-md bg-app border border-line px-1.5 text-right tabular-nums" />
                                <span className="text-muted w-20">{u}</span>
                            </div>
                        ))}
                        <input id="maryland-fuente-ala" value={my.fuenteAla} placeholder="Fuente del ala (material, literatura)"
                               onChange={(e) => { setMy((m) => ({ ...m, fuenteAla: e.target.value })); setMaryland(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted flex-1">Conector por</span>
                            <select id="maryland-conector-por" value={conectorPor} onChange={(e) => { setConectorPor(e.target.value as 'area' | 'alto_ancho'); setMaryland(null); }}
                                    className="h-7 rounded-md bg-app border border-line px-1.5">
                                <option value="area">área (sección redonda)</option>
                                <option value="alto_ancho">alto × ancho</option>
                            </select>
                        </div>
                        {(conectorPor === 'area' ? [['area', 'Sección del conector', 'mm²']] as const
                            : [['alto', 'Alto (ocluso-gingival)', 'mm'], ['ancho', 'Ancho (vestíbulo-lingual)', 'mm']] as const).map(([k, et, u]) => (
                            <div key={k} className="flex gap-1.5 items-center">
                                <span className="text-muted flex-1">{et}</span>
                                <input id={`maryland-${k}`} value={my[k]} onChange={(e) => { setMy((m) => ({ ...m, [k]: e.target.value })); setMaryland(null); }}
                                       className="w-16 h-7 rounded-md bg-app border border-line px-1.5 text-right tabular-nums" />
                                <span className="text-muted w-20">{u}</span>
                            </div>
                        ))}
                        <input id="maryland-fuente-conector" value={my.fuenteCon} placeholder="Fuente del conector"
                               onChange={(e) => { setMy((m) => ({ ...m, fuenteCon: e.target.value })); setMaryland(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        <label className="flex items-center gap-2">
                            <span className="flex-1">Base sobre el reborde (mm, opcional)<span className="block text-muted text-[11px]">negativa la comprime: el póntico ovoide; vacío, como quedó en el encerado</span></span>
                            <input id="maryland-base" value={my.base} onChange={(e) => { setMy((m) => ({ ...m, base: e.target.value })); setMaryland(null); }}
                                   className="w-16 h-7 rounded-md bg-app border border-line px-1.5 text-right" />
                        </label>
                        {my.base.trim() && (
                            <input id="maryland-fuente-base" value={my.fuenteBase} placeholder="Fuente de la separación (literatura)"
                                   onChange={(e) => { setMy((m) => ({ ...m, fuenteBase: e.target.value })); setMaryland(null); }}
                                   className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        )}
                        <button id="maryland-armar" disabled={!!ocupado || !clicsAla.length || !my.radio || !my.espesor || !my.cemento || (conectorPor === 'area' ? !my.area : !my.alto || !my.ancho) || !my.fuenteAla.trim() || !my.fuenteCon.trim() || (!!my.base.trim() && !my.fuenteBase.trim())}
                                onClick={() => void armarMaryland()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Armar el puente adhesivo</button>
                        {maryland && (
                            <div id="maryland-medidas" className="text-[12px] space-y-0.5 tabular-nums">
                                <div className="font-semibold">{maryland.aprueba ? 'Aprueba' : 'NO aprueba'}</div>
                                {maryland.avisos.map((t) => <div key={t} className="text-aviso">· {t}</div>)}
                                <div>Superficie de adhesión: {maryland.medidas.area_adhesion_mm2.toFixed(1)} mm²</div>
                                <div>Ala: {mm(maryland.medidas.espesor_ala_mm)} · cemento real {mm(maryland.medidas.cemento_minimo_mm)}</div>
                                {maryland.medidas.alas.map((a, i) => a.conector_seccion_min_mm2 != null && (
                                    <div key={i}>Conector{maryland.medidas.alas.length > 1 ? ` del ala ${i + 1}` : ''}: {a.conector_seccion_min_mm2.toFixed(1)} mm² en su parte más angosta
                                        {a.conector_alto_mm != null && ` · ${a.conector_alto_mm.toFixed(1)} × ${a.conector_ancho_mm?.toFixed(1)} mm`} (pedido {maryland.medidas.conector_pedido_mm2} mm²)</div>
                                ))}
                                {maryland.medidas.alas.length > 1 && maryland.medidas.alas.map((a, i) => (
                                    <div key={`a${i}`}>Ala {i + 1}: {a.area_adhesion_mm2.toFixed(1)} mm² de adhesión · {mm(a.espesor_ala_mm)}</div>
                                ))}
                                {maryland.medidas.alas.map((a, i) => (
                                    <div key={`b${i}`}>{maryland.medidas.alas.length > 1 ? `Ala ${i + 1}` : 'El ala'}: {a.se_ve_de_frente_mm2 > 0 ? `se ve de frente (${a.se_ve_de_frente_mm2.toFixed(1)} mm²)` : 'no se ve de frente'}</div>
                                ))}
                                {maryland.medidas.base_encia && maryland.medidas.base_encia.separacion_mediana_mm != null && (
                                    <div id="maryland-base-medida">Base sobre el reborde: {mm(maryland.medidas.base_encia.separacion_mediana_mm)} (mediana; pedido {mm(maryland.medidas.base_encia.separacion_declarada_mm)}) · se mete hasta {mm(maryland.medidas.base_encia.penetracion_max_mm)}</div>
                                )}
                                <div>{maryland.medidas.cerrada ? 'Cerrada' : 'NO cerrada'} · {maryland.medidas.piezas === 1 ? 'una pieza' : `${maryland.medidas.piezas} piezas`} · {maryland.medidas.volumen_mm3.toFixed(0)} mm³</div>
                                <a id="maryland-stl" href={archivoDelMotor(maryland.stl)} download className="text-acento font-bold">Descargar STL</a>
                                <div className="text-muted text-[11px]">Medido por Motor/maryland.py.</div>
                            </div>
                        )}
                    </div>
                )}
            </div>

            {guia && <GuiaTrabajo titulo="Encerado" lecciones={LECCIONES_ENCERADO} progreso={progresoGuia} sugerido={pasoEncerado(progresoGuia)}
                                  onCerrar={() => setGuia(false)} />}

            <div className="flex-1 relative">
                {arcada ? (
                    <LienzoCAD url={archivoDelMotor(arcada.malla.archivo)} antagonista={antagonista ? archivoDelMotor(antagonista.archivo) : null}
                               pieza={maryland ? archivoDelMotor(maryland.archivo) : encerado?.archivo ? archivoDelMotor(encerado.archivo) : null}
                               contornos={contornosAla.filter((k): k is [number, number, number][] => (k?.length ?? 0) >= 2)}
                               onClic={dibujandoAla !== null ? (p) => { const i = dibujandoAla; setContornosAla((c) => { const n = [...c]; n[i] = [...(n[i] ?? []), p]; return n; }); } : marcandoAla !== null ? (p) => { const i = marcandoAla; setMarcandoAla(null); setClicsAla((c) => { const n = [...c]; n[i] = p; return n; }); setMaryland(null); } : pincel ? tocar : colocando ? colocar : marcandoLM ? (p) => { setMarcandoLM(false); void encerar({ accion: 'linea_media', punto: p }, 'Corriendo el espejo a la línea media…'); } : null} clicSoloEscaneo={!pincel} />
                ) : (
                    <CasoCAD angosta={false} carpeta={carpeta} onCarpeta={setCarpeta} catalogo={catalogo} error={errorCaso}
                             cargando={leyendo} subiendo={subiendo} abierta={null}
                             onCatalogar={() => void catalogar()} onSubir={(a) => void subir(a)}
                             onNuevo={() => { setCasoSubido(null); setCatalogo(null); setArcada(null); setAntagonista(null); setRutaAntagonista(''); }}
                             onAbrir={(p) => void abrirArcada(p)} />
                )}
            </div>
        </div>
    );
}
