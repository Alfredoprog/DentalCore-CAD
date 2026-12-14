/**
 * LA CUBETA INDIVIDUAL (`?pantalla=cubeta`): la cubeta de impresión hecha sobre el escaneo de la arcada.
 *
 * 1. La arcada.
 * 2. Vía de salida y borde: el Motor los PROPONE (`cubeta_borde`) y se confirman o se corrigen; el borde se puede marcar a mano.
 * 3. Espaciador y pared, con su fuente.
 * 4. Topes, mango (plano o en L), apoyos para los dedos, perforaciones y ventanas (cada uno opcional): sus medidas y,
 *    los que van en un lugar, marcados sobre el escaneo.
 * 5. `cubeta`: la pantalla muestra lo que el Motor midió y sus avisos tal cual.
 */
import { useMemo, useState } from 'react';
import { VolverAlDiseno } from '../navegacion/pantallas';
import { archivoDelMotor, pedir, subirAlMotor, type Catalogo, type Cubeta, type CubetaBorde, type CubetaBordeSurco, type MallaAbierta, type PiezaCaso } from '../../motor';
import { CasoCAD } from '../diseno/CasoCAD';
import { LienzoCAD } from '../diseno/LienzoCAD';
import { BotonGuia, GuiaTrabajo, useGuiaAbierta } from '../tour/GuiaTrabajo';
import { LECCIONES_CUBETA, pasoCubeta, type ProgresoCubeta } from '../tour/leccionesCubeta';

const archivo = (p: PiezaCaso) => p.ruta.split('/').pop() ?? p.ruta;
const num = (t: string) => Number(t.replace(',', '.'));
const lleno = (t: string) => t.trim() !== '' && Number.isFinite(num(t));
const mm = (x: number | null | undefined, d = 2) => (x == null ? '—' : `${x.toFixed(d).replace('.', ',')} mm`);

const MEDIDAS = [
    { k: 'espaciador_mm', etiqueta: 'Espaciador', ayuda: 'el lugar del material de impresión, del tejido a la cubeta' },
    { k: 'espesor_mm', etiqueta: 'Pared', ayuda: 'el espesor de la cubeta' },
    { k: 'espesor_minimo_mm', etiqueta: 'Mínimo del material', ayuda: 'el de la resina, por su fabricante: por debajo no aprueba' },
] as const;
const MANGO = [
    { k: 'mango_largo_mm', etiqueta: 'Largo', ayuda: 'hacia afuera de la arcada, desde el borde incisal' },
    { k: 'mango_ancho_mm', etiqueta: 'Ancho', ayuda: '' },
    { k: 'mango_espesor_mm', etiqueta: 'Espesor', ayuda: 'no menos que el mínimo del material' },
] as const;
const APOYO = [
    { k: 'apoyo_mm', etiqueta: 'Diámetro', ayuda: 'de cada apoyo: donde se aprieta con el dedo para asentar la cubeta pareja' },
    { k: 'apoyo_alto_mm', etiqueta: 'Sobresale', ayuda: 'por encima de lo más alto del techo debajo; arriba es plano' },
] as const;
const PERFORACION = [
    { k: 'perforacion_mm', etiqueta: 'Diámetro', ayuda: 'de cada agujero' },
    { k: 'perforacion_paso_mm', etiqueta: 'Cada', ayuda: 'de centro a centro' },
] as const;

type Modo = 'borde' | 'surco' | 'topes' | 'mango' | 'ventanas' | 'apoyos' | null;

export function PantallaCubeta() {
    const [carpeta, setCarpeta] = useState(() => localStorage.getItem('cad.carpeta') ?? '');
    const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
    const [errorCaso, setErrorCaso] = useState<string | null>(null);
    const [leyendo, setLeyendo] = useState(false);
    const [subiendo, setSubiendo] = useState<string | null>(null);
    const [casoSubido, setCasoSubido] = useState<string | null>(null);
    const [arcada, setArcada] = useState<{ pieza: PiezaCaso; malla: MallaAbierta } | null>(null);
    const [retiro, setRetiro] = useState('');
    const [eje, setEje] = useState<[number, number, number] | null>(null);
    const [borde, setBorde] = useState<number[][]>([]);
    const [surco, setSurco] = useState<number[][]>([]);
    const [corto, setCorto] = useState('');
    const [fuenteSurco, setFuenteSurco] = useState('');
    const [delSurco, setDelSurco] = useState<CubetaBordeSurco['medido'] | null>(null);
    const [modo, setModo] = useState<Modo>(null);
    const [c, setC] = useState<Record<string, string>>({});
    const [fuente, setFuente] = useState('');
    const [topes, setTopes] = useState<number[][]>([]);
    const [ventanas, setVentanas] = useState<number[][]>([]);
    const [mango, setMango] = useState<number[] | null>(null);
    const [apoyos, setApoyos] = useState<number[][]>([]);
    const [ocupado, setOcupado] = useState<string | null>(null);
    const [aviso, setAviso] = useState<string[]>([]);
    const [cubeta, setCubeta] = useState<Cubeta | null>(null);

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
        setEje(null); setBorde([]); setTopes([]); setVentanas([]); setMango(null); setApoyos([]); setCubeta(null); setAviso([]); setModo(null);
    };
    const proponer = async () => {
        if (!arcada) return;
        setOcupado('Proponiendo la vía de salida y el borde…'); setCubeta(null);
        const r = await pedir<CubetaBorde>('cubeta_borde', { malla: arcada.malla.malla, eje: eje ?? undefined, retiro_mm: num(retiro) });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.aprueba && r.resultado.eje && r.resultado.borde) { setEje(r.resultado.eje); setBorde(r.resultado.borde); setModo(null); }
    };
    const subirAlBorde = async () => {
        if (!arcada || surco.length < 3) return;
        setOcupado('Subiendo el fondo del surco al borde…'); setCubeta(null);
        const r = await pedir<CubetaBordeSurco>('cubeta_borde_surco', { malla: arcada.malla.malla, eje: eje ?? undefined, surco, corto_mm: num(corto), fuente: fuenteSurco });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.aprueba && r.resultado.eje && r.resultado.borde) {
            setEje(r.resultado.eje); setBorde(r.resultado.borde); setDelSurco(r.resultado.medido ?? null); setModo(null);
        }
    };
    const armar = async () => {
        if (!arcada || !eje) return;
        setOcupado('Armando la cubeta (alrededor de un minuto)…');
        const cotas: Record<string, unknown> = { fuente };
        for (const { k } of [...MEDIDAS, ...MANGO, ...APOYO, ...PERFORACION]) if (lleno(c[k] ?? '')) cotas[k] = num(c[k]);
        if (mango && lleno(c.mango_alto_mm ?? '')) cotas.mango_alto_mm = num(c.mango_alto_mm);
        if (lleno(c.tope_mm ?? '')) cotas.tope_mm = num(c.tope_mm);
        if (lleno(c.ventana_mm ?? '')) cotas.ventana_mm = num(c.ventana_mm);
        const r = await pedir<Cubeta>('cubeta', { malla: arcada.malla.malla, eje, borde, cotas, topes, mango, ventanas, apoyos });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        setCubeta(r.resultado.archivo ? r.resultado : null);
        setModo(null);
    };

    const medidasListas = MEDIDAS.every(({ k }) => lleno(c[k] ?? '')) && fuente.trim() !== '';
    const extrasBien = (topes.length === 0 || lleno(c.tope_mm ?? '')) && (ventanas.length === 0 || lleno(c.ventana_mm ?? '')) && (!mango || MANGO.every(({ k }) => lleno(c[k] ?? '')))
        && (apoyos.length === 0 || APOYO.every(({ k }) => lleno(c[k] ?? '')))
        && (PERFORACION.every(({ k }) => lleno(c[k] ?? '')) || PERFORACION.every(({ k }) => !lleno(c[k] ?? '')));
    const [guia, setGuia] = useGuiaAbierta('cubeta');
    const progreso: ProgresoCubeta = {
        archivos: piezas.length > 0, arcada: !!arcada, eje: !!eje, puntosBorde: borde.length, medidas: medidasListas,
        topes: topes.length, mango: !!mango, cubeta: !!cubeta, aprueba: !!cubeta?.aprueba,
    };
    const curva = borde.length > 1 ? [...borde, borde[0]] : null;
    const campo = (k: string, etiqueta: string, ayuda: string) => (
        <div key={k} className="flex gap-1.5 items-center" title={ayuda}>
            <span className="text-muted flex-1">{etiqueta}</span>
            <input id={`cubeta-${k}`} value={c[k] ?? ''} placeholder="mm" onChange={(e) => { setC((x) => ({ ...x, [k]: e.target.value })); setCubeta(null); }}
                   className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
        </div>
    );
    const boton = (m: Exclude<Modo, null>, id: string, texto: string) => (
        <button id={id} onClick={() => { setModo(modo === m ? null : m); setCubeta(null); if (m === 'borde' && modo !== 'borde') setBorde([]); if (m === 'surco' && modo !== 'surco') { setSurco([]); setDelSurco(null); } }}
                className={`h-7 px-2 rounded-md border ${modo === m ? 'border-acento text-acento font-bold' : 'border-line'}`}>{modo === m ? 'Listo' : texto}</button>
    );
    const clic = (p: number[]) => {
        if (modo === 'borde') setBorde((b) => [...b, p]);
        else if (modo === 'surco') setSurco((b) => [...b, p]);
        else if (modo === 'topes') setTopes((t) => [...t, p]);
        else if (modo === 'ventanas') setVentanas((v) => [...v, p]);
        else if (modo === 'apoyos') setApoyos((v) => [...v, p]);
        else if (modo === 'mango') { setMango(p); setModo(null); }
    };
    const m = cubeta?.medido;

    return (
        <div className="h-screen flex bg-app text-ink text-[13px]">
            <div className="w-[360px] shrink-0 p-4 space-y-3 overflow-auto border-r border-line">
                <VolverAlDiseno actual="cubeta" />
                <div className="flex items-center gap-2">
                    <div className="flex-1 font-extrabold text-[16px]">Cubeta individual</div>
                    <BotonGuia abierta={guia} onClick={() => setGuia(!guia)} />
                </div>
                {!arcada && <div className="text-muted">Elegí el escaneo de la arcada a la que se le va a tomar la impresión.</div>}

                {arcada && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">1 · Arcada</div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted truncate flex-1" title={arcada.pieza.ruta}>{archivo(arcada.pieza)}</span>
                            <button onClick={() => { setArcada(null); setCubeta(null); }} className="h-7 px-2 rounded-md border border-line">Cambiar</button>
                        </div>
                    </div>
                )}

                {arcada && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">2 · Vía de salida y borde</div>
                        <div className="flex gap-1.5 items-center" title="cuánto adentro del borde del escaneo termina la cubeta, en planta">
                            <span className="text-muted flex-1">Borde adentro del escaneo</span>
                            <input id="cubeta-retiro" value={retiro} placeholder="mm" onChange={(e) => setRetiro(e.target.value)}
                                   className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                        </div>
                        <button id="cubeta-proponer" disabled={!!ocupado || !lleno(retiro)} onClick={() => void proponer()}
                                className="w-full h-7 rounded-md bg-acento text-white font-bold disabled:opacity-50">Proponer</button>
                        {eje && (
                            <div className="flex gap-1.5 items-center">
                                <span className="tabular-nums text-muted truncate">Vía ({eje.map((x) => x.toFixed(2)).join(', ')})</span>
                                <button onClick={() => { setEje([-eje[0], -eje[1], -eje[2]] as [number, number, number]); setCubeta(null); }}
                                        className="ml-auto h-7 px-2 rounded-md border border-line">Invertir</button>
                            </div>
                        )}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Borde: {borde.length ? `${borde.length} puntos` : 'sin marcar'}</span>
                            <span className="ml-auto" />
                            {boton('borde', 'cubeta-marcar', 'Marcar a mano')}
                            {modo === 'borde' && borde.length > 0 && <button onClick={() => setBorde((b) => b.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                        </div>
                        {modo === 'borde' && <div className="text-muted">Clic sobre el escaneo, en orden, dando la vuelta: el borde se cierra solo.</div>}
                        <div className="pt-1 border-t border-line text-muted">O desde el fondo del surco: marcalo sobre el escaneo y el programa sube cada punto por la pendiente lo que pidas, como la línea que se dibuja en el yeso antes del fondo.</div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Fondo del surco: {surco.length ? `${surco.length} puntos` : 'sin marcar'}</span>
                            <span className="ml-auto" />
                            {boton('surco', 'cubeta-marcar-surco', 'Marcar el fondo')}
                            {modo === 'surco' && surco.length > 0 && <button onClick={() => setSurco((b) => b.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                        </div>
                        {modo === 'surco' && <div className="text-muted">Clic en el fondo del surco, en orden, dando la vuelta. En el paladar, por la línea de vibración: ahí no hay pendiente y el borde queda donde marcás.</div>}
                        <div className="flex gap-1.5 items-center" title="cuánto antes del fondo del surco termina la cubeta (para el recortado muscular), medido a lo largo de la vía de salida">
                            <span className="text-muted flex-1">Antes del fondo</span>
                            <input id="cubeta-corto" value={corto} placeholder="mm" onChange={(e) => setCorto(e.target.value)}
                                   className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                        </div>
                        <input id="cubeta-fuente-surco" value={fuenteSurco} placeholder="Fuente (técnica de impresión, literatura…)" onChange={(e) => setFuenteSurco(e.target.value)}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        <button id="cubeta-surco-al-borde" disabled={!!ocupado || surco.length < 3 || !lleno(corto) || !fuenteSurco.trim()} onClick={() => void subirAlBorde()}
                                className="w-full h-7 rounded-md bg-acento text-white font-bold disabled:opacity-50">Borde desde el surco</button>
                        {delSurco && <div id="cubeta-surco-medido" className="tabular-nums">Llegaron {delSurco.llegaron} de {delSurco.puntos}; subieron {delSurco.subio_mm ? `${delSurco.subio_mm.min.toFixed(2)} a ${delSurco.subio_mm.max.toFixed(2)} mm (mediana ${delSurco.subio_mm.mediana.toFixed(2)})` : '—'}; lo más que se corrió en planta, {delSurco.corrido_max_mm.toFixed(1)} mm</div>}
                    </div>
                )}

                {arcada && eje && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">3 · Espaciador y pared</div>
                        <div className="text-muted">Dependen del material de impresión y de la resina: sin valores por defecto.</div>
                        {MEDIDAS.map(({ k, etiqueta, ayuda }) => campo(k, etiqueta, ayuda))}
                        <input id="cubeta-fuente" value={fuente} placeholder="Fuente (material de impresión, IFU de la resina…)" onChange={(e) => { setFuente(e.target.value); setCubeta(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                    </div>
                )}

                {arcada && eje && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">4 · Topes, mango, apoyos, perforaciones y ventanas</div>
                        <div className="text-muted">Cada uno es opcional: lo que quede vacío no se agrega.</div>
                        {campo('tope_mm', 'Diámetro de cada tope', 'columna que cruza el espaciador y apoya en el diente')}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Topes: {topes.length || 'ninguno'}</span>
                            <span className="ml-auto" />
                            {boton('topes', 'cubeta-marcar-topes', 'Marcar topes')}
                            {topes.length > 0 && <button onClick={() => setTopes((t) => t.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                        </div>
                        {modo === 'topes' && <div className="text-muted">Clic en las puntas de cúspide o los bordes incisales donde apoya.</div>}
                        <div className="pt-1 text-muted font-semibold">Mango</div>
                        {MANGO.map(({ k, etiqueta, ayuda }) => campo(k, etiqueta, ayuda))}
                        {campo('mango_alto_mm', 'Brazo que sube (opcional)', 'en la punta, a lo largo de la vía de salida: el mango en L, para tomarlo por fuera de los labios; vacío = placa plana')}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">{mango ? 'Marcado' : 'Sin mango'}</span>
                            <span className="ml-auto" />
                            {boton('mango', 'cubeta-marcar-mango', 'Marcar el mango')}
                            {mango && <button onClick={() => setMango(null)} className="h-7 px-2 rounded-md border border-line">Quitar</button>}
                        </div>
                        {modo === 'mango' && <div className="text-muted">Clic en el borde incisal de adelante: el mango sale de ahí hacia afuera.</div>}
                        <div className="pt-1 text-muted font-semibold">Apoyos para los dedos</div>
                        {APOYO.map(({ k, etiqueta, ayuda }) => campo(k, etiqueta, ayuda))}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Apoyos: {apoyos.length || 'ninguno'}</span>
                            <span className="ml-auto" />
                            {boton('apoyos', 'cubeta-marcar-apoyos', 'Marcar apoyos')}
                            {apoyos.length > 0 && <button onClick={() => setApoyos((v) => v.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                        </div>
                        {modo === 'apoyos' && <div className="text-muted">Clic sobre los premolares, uno de cada lado: ahí se aprieta para asentarla.</div>}
                        <div className="pt-1 text-muted font-semibold">Perforaciones</div>
                        {PERFORACION.map(({ k, etiqueta, ayuda }) => campo(k, etiqueta, ayuda))}
                        <div className="pt-1 text-muted font-semibold">Ventanas (cubeta abierta, implantes)</div>
                        {campo('ventana_mm', 'Diámetro de cada ventana', 'agujero por la vía de salida sobre cada transferente, para desatornillarlo')}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Ventanas: {ventanas.length || 'ninguna'}</span>
                            <span className="ml-auto" />
                            {boton('ventanas', 'cubeta-marcar-ventanas', 'Marcar ventanas')}
                            {ventanas.length > 0 && <button onClick={() => setVentanas((v) => v.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                        </div>
                        {modo === 'ventanas' && <div className="text-muted">Clic arriba de cada transferente.</div>}
                        <button id="cubeta-armar" disabled={!!ocupado || !medidasListas || !extrasBien || borde.length < 3} onClick={() => void armar()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Armar la cubeta</button>
                    </div>
                )}

                {ocupado && <div className="text-muted">{ocupado}</div>}
                {aviso.length > 0 && (
                    <div id="cubeta-avisos" className={`p-2 rounded-md border ${cubeta?.aprueba ? 'border-green-600' : 'border-amber-500'}`}>
                        {cubeta && <div className="font-semibold">{cubeta.aprueba ? 'La cubeta aprueba' : 'La cubeta NO aprueba'}</div>}
                        {aviso.map((a) => <div key={a} className="text-[12px] mt-1">· {a}</div>)}
                    </div>
                )}
                {cubeta && m && (
                    <div id="cubeta-medidas" className="p-3 rounded-xl bg-surface border border-line space-y-1 tabular-nums text-[12px]">
                        <div className="font-bold text-[13px]">Medido sobre la malla</div>
                        {cubeta.aprueba && <div className="font-semibold text-green-700">La cubeta aprueba</div>}
                        <div>Espaciador: mediana {mm(m.espaciador?.mediana_mm, 3)} · lo menos {mm(m.espaciador?.min_mm, 3)}</div>
                        <div>Pared, lejos del borde: lo más fino {mm(m.pared.min_mm)} · mediana {mm(m.pared.mediana_mm)} (mín. del material {mm(m.pared.minimo_mm, 1)})</div>
                        <div className="text-muted">En el filo del borde: {mm(m.pared.borde_min_mm)}</div>
                        {m.topes.length > 0 && <div>Topes: {m.topes.filter((t) => t.toca_la_cubeta).length} de {m.topes.length} llegan al techo</div>}
                        {m.mango && <div>Mango {mm(m.mango.largo_mm, 0)} × {mm(m.mango.ancho_mm, 0)} · sale {mm(m.mango.sale_mm, 1)}{m.mango.sube_mm > 0.05 ? ` · el brazo sube ${mm(m.mango.sube_mm, 1)}` : ''} · al tejido {mm(m.mango.al_tejido_min_mm)}</div>}
                        {m.apoyos.length > 0 && <div id="cubeta-apoyos-medido">Apoyos: {m.apoyos.filter((x) => x.toca_la_cubeta && x.entero).length} de {m.apoyos.length} enteros sobre el techo · sobresalen {m.apoyos.map((x) => mm(x.sobre_el_techo_mm, 1)).join(', ')}</div>}
                        {m.ventanas.length > 0 && <div id="cubeta-ventanas-medido">Ventanas: {m.ventanas.filter((v) => v.libre).length} de {m.ventanas.length} abiertas de lado a lado{m.ventanas.some((v) => v.rodeada < 1) ? ' · alguna corta el borde' : ' · todas rodeadas de pared'}</div>}
                        {m.perforaciones.hechas > 0 && <div>Perforaciones: {m.perforaciones.atraviesan} de {m.perforaciones.hechas} atraviesan</div>}
                        <div>{cubeta.cuerpos === 1 ? 'Una sola pieza' : `${cubeta.cuerpos} partes`} · {cubeta.estanca ? 'estanca' : 'NO estanca'} · {cubeta.volumen_mm3.toFixed(0)} mm³</div>
                        {cubeta.stl && <a id="cubeta-stl" href={archivoDelMotor(cubeta.stl)} download className="text-acento font-bold">Descargar STL</a>}
                        <div className="text-muted">Medido por Motor/cubeta.py.</div>
                    </div>
                )}
            </div>

            {guia && <GuiaTrabajo titulo="Cubeta individual" lecciones={LECCIONES_CUBETA} progreso={progreso} sugerido={pasoCubeta(progreso)}
                                  onCerrar={() => setGuia(false)} />}

            <div className="flex-1 relative">
                {arcada ? (
                    <LienzoCAD url={archivoDelMotor(arcada.malla.archivo)} pieza={cubeta?.archivo ? archivoDelMotor(cubeta.archivo) : null} margen={curva}
                               anclajes={modo === 'borde' ? borde : modo === 'surco' ? surco : [...topes, ...ventanas, ...apoyos, ...(mango ? [mango] : [])]} onClic={modo ? clic : null} clicSoloEscaneo />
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
