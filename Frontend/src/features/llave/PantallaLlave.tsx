/**
 * LA LLAVE DE REDUCCIÓN (`?pantalla=llave`): la guía impresa para tallar, sacada del objetivo (el encerado sobre la arcada,
 * o el escaneo sano si se restaura la misma forma).
 *
 * 1. El objetivo y, si ya está, el escaneo con los dientes tallados (para medir la reducción).
 * 2. Vía de entrada y borde: el Motor los PROPONE (`cubeta_borde`, la misma huella que la cubeta) y se corrigen.
 * 3. Holgura, pared, mínimo del material, ancho de ranura (y la reducción mínima, opcional), con su fuente.
 * 4. Las ranuras (vertical, horizontal o en cruz), marcadas sobre cada diente que se talla, y su lado; y los canales
 *    para la fresa, con el tope a la profundidad pedida.
 * 5. `llave_reduccion`: la pantalla muestra lo que el Motor midió y sus avisos tal cual.
 */
import { useMemo, useState } from 'react';
import { VolverAlDiseno } from '../navegacion/pantallas';
import { archivoDelMotor, pedir, subirAlMotor, type Catalogo, type CubetaBorde, type Llave, type LlaveEtapas, type MallaAbierta, type PiezaCaso, type ReduccionCara } from '../../motor';
import { CasoCAD } from '../diseno/CasoCAD';
import { LienzoCAD } from '../diseno/LienzoCAD';
import { BotonGuia, GuiaTrabajo, useGuiaAbierta } from '../tour/GuiaTrabajo';
import { LECCIONES_LLAVE, pasoLlave, type ProgresoLlave } from '../tour/leccionesLlave';

const archivo = (p: PiezaCaso) => p.ruta.split('/').pop() ?? p.ruta;
const num = (t: string) => Number(t.replace(',', '.'));
const lleno = (t: string) => t.trim() !== '' && Number.isFinite(num(t));
const mm = (x: number | null | undefined, d = 2) => (x == null ? '—' : `${x.toFixed(d).replace('.', ',')} mm`);

const MEDIDAS = [
    { k: 'holgura_mm', etiqueta: 'Holgura de asiento', ayuda: 'del objetivo a la cara de adentro de la llave: para que entre sin forzar' },
    { k: 'espesor_mm', etiqueta: 'Pared', ayuda: 'el espesor de la llave' },
    { k: 'espesor_minimo_mm', etiqueta: 'Mínimo del material', ayuda: 'el de la resina, por su fabricante' },
    { k: 'ranura_mm', etiqueta: 'Ancho de la ranura', ayuda: 'por donde se mira o entra la sonda' },
] as const;

const CANAL = [
    { k: 'canal_fresa_mm', etiqueta: 'Diámetro de la fresa', ayuda: 'el agujero es este más la holgura' },
    { k: 'canal_fresa_largo_mm', etiqueta: 'Del tope a la punta', ayuda: 'el largo de la fresa desde su cuello o anillo de tope, del fabricante' },
    { k: 'canal_profundidad_mm', etiqueta: 'Profundidad', ayuda: 'cuánto entra la punta en el diente: la reducción, con su fuente' },
] as const;

const ETAPAS = [
    { k: 'incisal', etiqueta: '1 · Reducción incisal', ayuda: 'ventana de lado a lado: su piso queda a esta distancia debajo del borde incisal' },
    { k: 'vestibular_incisal', etiqueta: '2 · Vestibular, mitad incisal', ayuda: 'ventana en la pared vestibular, de la división al borde incisal' },
    { k: 'vestibular_cervical', etiqueta: '3 · Vestibular, mitad cervical', ayuda: 'ventana en la pared vestibular, del margen a la división' },
    { k: 'cervical', etiqueta: '4 · Margen cervical', ayuda: 'banda del ancho de la ranura centrada en el margen' },
] as const;
type PuntoEtapa = 'incisal' | 'division' | 'margen';

const cara = (nombre: string, x: ReduccionCara | null) => (x
    ? <div>{nombre}: mediana {mm(x.mediana_mm)} · de {mm(x.min_mm)} a {mm(x.max_mm)} <span className="text-muted">(el 90 % pasa {mm(x.p10_mm)})</span></div>
    : <div className="text-muted">{nombre}: no se talló en la ranura</div>);

export function PantallaLlave() {
    const [carpeta, setCarpeta] = useState(() => localStorage.getItem('cad.carpeta') ?? '');
    const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
    const [errorCaso, setErrorCaso] = useState<string | null>(null);
    const [leyendo, setLeyendo] = useState(false);
    const [subiendo, setSubiendo] = useState<string | null>(null);
    const [casoSubido, setCasoSubido] = useState<string | null>(null);
    const [objetivo, setObjetivo] = useState<{ pieza: PiezaCaso; malla: MallaAbierta } | null>(null);
    const [tallada, setTallada] = useState<{ pieza: PiezaCaso; malla: MallaAbierta } | null>(null);
    const [retiro, setRetiro] = useState('');
    const [eje, setEje] = useState<[number, number, number] | null>(null);
    const [borde, setBorde] = useState<number[][]>([]);
    const [modo, setModo] = useState<'borde' | 'ranuras' | 'canales' | PuntoEtapa | null>(null);
    const [pe, setPe] = useState<Partial<Record<PuntoEtapa, number[]>>>({});
    const [prof, setProf] = useState<Record<string, string>>({});
    const [fuenteEtapas, setFuenteEtapas] = useState('');
    const [etapas, setEtapas] = useState<LlaveEtapas | null>(null);
    const [verGuia, setVerGuia] = useState(0);
    const [c, setC] = useState<Record<string, string>>({});
    const [fuente, setFuente] = useState('');
    const [minima, setMinima] = useState('');
    const [fuenteMinima, setFuenteMinima] = useState('');
    const [lado, setLado] = useState<'vestibular' | 'lingual'>('vestibular');
    const [tipo, setTipo] = useState<'vertical' | 'horizontal' | 'cruz'>('vertical');
    const [ranuras, setRanuras] = useState<{ punto: number[]; lado: 'vestibular' | 'lingual'; tipo: 'vertical' | 'horizontal' | 'cruz' }[]>([]);
    const [canales, setCanales] = useState<number[][]>([]);
    const [fuenteCanal, setFuenteCanal] = useState('');
    const [ocupado, setOcupado] = useState<string | null>(null);
    const [aviso, setAviso] = useState<string[]>([]);
    const [llave, setLlave] = useState<Llave | null>(null);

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
    const abrir = async (p: PiezaCaso, como: 'objetivo' | 'tallada') => {
        setOcupado(como === 'objetivo' ? 'Abriendo el objetivo…' : 'Abriendo lo tallado…');
        const r = await pedir<MallaAbierta>('abrir_malla', { ruta: p.ruta });
        setOcupado(null);
        if (!r.ok) { setErrorCaso(r.error); return; }
        setLlave(null); setAviso([]);
        if (como === 'tallada') { setTallada({ pieza: p, malla: r.resultado }); return; }
        setObjetivo({ pieza: p, malla: r.resultado });
        setEje(null); setBorde([]); setRanuras([]); setCanales([]); setModo(null);
    };
    const proponer = async () => {
        if (!objetivo) return;
        setOcupado('Proponiendo la vía de entrada y el borde…'); setLlave(null);
        const r = await pedir<CubetaBorde>('cubeta_borde', { malla: objetivo.malla.malla, eje: eje ?? undefined, retiro_mm: num(retiro) });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.aprueba && r.resultado.eje && r.resultado.borde) { setEje(r.resultado.eje); setBorde(r.resultado.borde); setModo(null); }
    };
    const armar = async () => {
        if (!objetivo || !eje) return;
        setOcupado('Armando la llave (uno o dos minutos)…');
        const cotas: Record<string, unknown> = { fuente };
        for (const { k } of MEDIDAS) cotas[k] = num(c[k] ?? '');
        if (lleno(minima)) { cotas.reduccion_minima_mm = num(minima); cotas.fuente_reduccion = fuenteMinima; }
        if (lleno(c.ranura_largo_mm ?? '')) cotas.ranura_largo_mm = num(c.ranura_largo_mm);
        if (canales.length) {
            for (const { k } of CANAL) cotas[k] = num(c[k] ?? '');
            cotas.fuente_reduccion = lleno(minima) ? `${fuenteMinima} · ${fuenteCanal}` : fuenteCanal;
        }
        const r = await pedir<Llave>('llave_reduccion', { malla: objetivo.malla.malla, eje, borde, cotas, ranuras, canales, tallada: tallada?.malla.malla });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        setLlave(r.resultado.archivo ? r.resultado : null); setEtapas(null);
        setModo(null);
    };

    const armarEtapas = async () => {
        if (!objetivo || !eje || !pe.incisal || !pe.division || !pe.margen) return;
        setOcupado('Armando una guía por etapa (uno o dos minutos cada una)…'); setLlave(null);
        const cotas: Record<string, unknown> = { fuente, fuente_reduccion: fuenteEtapas, ranura_largo_mm: num(c.ranura_largo_mm ?? '') };
        for (const { k } of MEDIDAS) cotas[k] = num(c[k] ?? '');
        const profundidades = Object.fromEntries(ETAPAS.filter(({ k }) => lleno(prof[k] ?? '')).map(({ k }) => [k, num(prof[k])]));
        const talladas = tallada ? Object.fromEntries(Object.keys(profundidades).map((k) => [k, tallada.malla.malla])) : {};
        const r = await pedir<LlaveEtapas>('llave_etapas', { malla: objetivo.malla.malla, eje, borde, cotas, incisal: pe.incisal, division: pe.division, margen: pe.margen, profundidades, talladas });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        setEtapas(r.resultado.guias?.length ? r.resultado : null); setVerGuia(0);
        setModo(null);
    };
    const etapasListas = MEDIDAS.every(({ k }) => lleno(c[k] ?? '')) && fuente.trim() !== '' && lleno(c.ranura_largo_mm ?? '')
        && !!pe.incisal && !!pe.division && !!pe.margen && ETAPAS.some(({ k }) => lleno(prof[k] ?? '')) && fuenteEtapas.trim() !== '';
    const guiaVista = etapas?.guias?.[verGuia] ?? null;
    const medidasListas = MEDIDAS.every(({ k }) => lleno(c[k] ?? '')) && fuente.trim() !== ''
        && (!lleno(minima) || fuenteMinima.trim() !== '')
        && (!ranuras.some((r) => r.tipo !== 'vertical') || lleno(c.ranura_largo_mm ?? ''))
        && (!canales.length || (CANAL.every(({ k }) => lleno(c[k] ?? '')) && fuenteCanal.trim() !== ''));
    const [guia, setGuia] = useGuiaAbierta('llave');
    const progreso: ProgresoLlave = {
        archivos: piezas.length > 0, objetivo: !!objetivo, tallada: !!tallada, eje: !!eje, puntosBorde: borde.length,
        medidas: medidasListas, ranuras: ranuras.length, llave: !!llave, aprueba: !!llave?.aprueba,
    };
    // armada la llave, el borde que usó: el dibujado más lo que envuelve el borde del escaneo
    const usado = llave?.medido.borde_usado ?? borde;
    const curva = usado.length > 1 ? [...usado, usado[0]] : null;
    const campo = (k: string, etiqueta: string, ayuda: string) => (
        <div key={k} className="flex gap-1.5 items-center" title={ayuda}>
            <span className="text-muted flex-1">{etiqueta}</span>
            <input id={`llave-${k}`} value={c[k] ?? ''} placeholder="mm" onChange={(e) => { setC((x) => ({ ...x, [k]: e.target.value })); setLlave(null); }}
                   className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
        </div>
    );
    const boton = (m: 'borde' | 'ranuras' | 'canales', id: string, texto: string) => (
        <button id={id} onClick={() => { setModo(modo === m ? null : m); setLlave(null); if (m === 'borde' && modo !== 'borde') setBorde([]); }}
                className={`h-7 px-2 rounded-md border ${modo === m ? 'border-acento text-acento font-bold' : 'border-line'}`}>{modo === m ? 'Listo' : texto}</button>
    );
    const clic = (p: number[]) => {
        if (modo === 'borde') setBorde((b) => [...b, p]);
        else if (modo === 'ranuras') setRanuras((r) => [...r, { punto: p, lado, tipo }]);
        else if (modo === 'canales') setCanales((x) => [...x, p]);
        else if (modo === 'incisal' || modo === 'division' || modo === 'margen') { const k = modo; setPe((x) => ({ ...x, [k]: p })); setEtapas(null); setModo(null); }
    };
    const m = llave?.medido;
    const otras = piezas.filter((p) => p.ruta !== objetivo?.pieza.ruta);

    return (
        <div className="h-screen flex bg-app text-ink text-[13px]">
            <div className="w-[360px] shrink-0 p-4 space-y-3 overflow-auto border-r border-line">
                <VolverAlDiseno actual="llave" />
                <div className="flex items-center gap-2">
                    <div className="flex-1 font-extrabold text-[16px]">Llave de reducción</div>
                    <BotonGuia abierta={guia} onClick={() => setGuia(!guia)} />
                </div>
                {!objetivo && <div className="text-muted">Elegí el objetivo: el encerado sobre la arcada (o el escaneo sano, si se restaura la misma forma).</div>}

                {objetivo && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">1 · Objetivo y lo tallado</div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Objetivo:</span>
                            <span className="truncate flex-1" title={objetivo.pieza.ruta}>{archivo(objetivo.pieza)}</span>
                            <button onClick={() => { setObjetivo(null); setTallada(null); setLlave(null); }} className="h-7 px-2 rounded-md border border-line">Cambiar</button>
                        </div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Lo tallado:</span>
                            <span className="truncate flex-1">{tallada ? archivo(tallada.pieza) : 'sin cargar (opcional)'}</span>
                            {tallada && <button onClick={() => { setTallada(null); setLlave(null); }} className="h-7 px-2 rounded-md border border-line">Quitar</button>}
                        </div>
                        {!tallada && otras.length > 0 && (
                            <div className="space-y-1">
                                <div className="text-muted">Si ya está tallado, elegí ese escaneo para medir la reducción:</div>
                                {otras.map((p) => (
                                    <button key={p.ruta} id={`llave-tallada-${archivo(p)}`} onClick={() => void abrir(p, 'tallada')}
                                            className="w-full text-left h-7 px-2 rounded-md border border-line truncate">{archivo(p)}</button>
                                ))}
                            </div>
                        )}
                    </div>
                )}

                {objetivo && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">2 · Vía de entrada y borde</div>
                        <div className="flex gap-1.5 items-center" title="cuánto adentro del borde del escaneo termina la llave, en planta">
                            <span className="text-muted flex-1">Borde adentro del escaneo</span>
                            <input id="llave-retiro" value={retiro} placeholder="mm" onChange={(e) => setRetiro(e.target.value)}
                                   className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                        </div>
                        <button id="llave-proponer" disabled={!!ocupado || !lleno(retiro)} onClick={() => void proponer()}
                                className="w-full h-7 rounded-md bg-acento text-white font-bold disabled:opacity-50">Proponer</button>
                        {eje && (
                            <div className="flex gap-1.5 items-center">
                                <span className="tabular-nums text-muted truncate">Vía ({eje.map((x) => x.toFixed(2)).join(', ')})</span>
                                <button onClick={() => { setEje([-eje[0], -eje[1], -eje[2]] as [number, number, number]); setLlave(null); }}
                                        className="ml-auto h-7 px-2 rounded-md border border-line">Invertir</button>
                            </div>
                        )}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Borde: {borde.length ? `${borde.length} puntos` : 'sin marcar'}</span>
                            <span className="ml-auto" />
                            {boton('borde', 'llave-marcar', 'Marcar a mano')}
                            {modo === 'borde' && borde.length > 0 && <button onClick={() => setBorde((b) => b.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                        </div>
                        {modo === 'borde' && <div className="text-muted">Clic sobre el escaneo, en orden, dando la vuelta: abarcá los dientes que se tallan y uno o dos vecinos de cada lado, donde apoya.</div>}
                    </div>
                )}

                {objetivo && eje && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">3 · Medidas</div>
                        <div className="text-muted">Dependen de la resina y de la impresora: sin valores por defecto.</div>
                        {MEDIDAS.map(({ k, etiqueta, ayuda }) => campo(k, etiqueta, ayuda))}
                        <input id="llave-fuente" value={fuente} placeholder="Fuente (IFU de la resina, ajuste de la impresora…)" onChange={(e) => { setFuente(e.target.value); setLlave(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        <div className="pt-1 text-muted font-semibold">Reducción mínima (opcional)</div>
                        <div className="flex gap-1.5 items-center" title="si se carga, avisa donde la reducción medida (mediana) queda por debajo">
                            <span className="text-muted flex-1">La del material de la restauración</span>
                            <input id="llave-minima" value={minima} placeholder="mm" onChange={(e) => { setMinima(e.target.value); setLlave(null); }}
                                   className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                        </div>
                        {lleno(minima) && (
                            <input id="llave-fuente-minima" value={fuenteMinima} placeholder="Fuente de esa reducción (fabricante, protocolo)" onChange={(e) => { setFuenteMinima(e.target.value); setLlave(null); }}
                                   className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        )}
                    </div>
                )}

                {objetivo && eje && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">4 · Ranuras y canales</div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted flex-1">Forma</span>
                            {(['vertical', 'horizontal', 'cruz'] as const).map((t) => (
                                <button key={t} id={`llave-tipo-${t}`} onClick={() => setTipo(t)}
                                        className={`h-7 px-2 rounded-md border ${tipo === t ? 'border-acento text-acento font-bold' : 'border-line'}`}>{t === 'vertical' ? 'Vertical' : t === 'horizontal' ? 'Horizontal' : 'Cruz'}</button>
                            ))}
                        </div>
                        {(tipo !== 'vertical' || ranuras.some((r) => r.tipo !== 'vertical')) && campo('ranura_largo_mm', 'Largo (horizontal y cruz)', 'a lo largo de la arcada; en la cruz, también el alto del brazo vertical')}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted flex-1">Del lado</span>
                            {(['vestibular', 'lingual'] as const).map((l) => (
                                <button key={l} id={`llave-lado-${l}`} onClick={() => setLado(l)}
                                        className={`h-7 px-2 rounded-md border ${lado === l ? 'border-acento text-acento font-bold' : 'border-line'}`}>{l === 'vestibular' ? 'Vestibular' : 'Lingual'}</button>
                            ))}
                        </div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Ranuras: {ranuras.length || 'ninguna'}</span>
                            <span className="ml-auto" />
                            {boton('ranuras', 'llave-marcar-ranuras', 'Marcar ranuras')}
                            {ranuras.length > 0 && <button onClick={() => setRanuras((r) => r.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                        </div>
                        {modo === 'ranuras' && <div className="text-muted">{tipo === 'vertical' ? 'Clic en el borde incisal (o el surco central) de cada diente que se talla.' : 'Clic sobre la cara, a la altura que querés ver: la ranura corta sólo esa pared.'}</div>}
                        <div className="pt-1 text-muted font-semibold">Canales para la fresa (opcional)</div>
                        {CANAL.map(({ k, etiqueta, ayuda }) => campo(k, etiqueta, ayuda))}
                        <input id="llave-fuente-canal" value={fuenteCanal} placeholder="Fuente de la profundidad y de la fresa" onChange={(e) => { setFuenteCanal(e.target.value); setLlave(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Canales: {canales.length || 'ninguno'}</span>
                            <span className="ml-auto" />
                            {boton('canales', 'llave-marcar-canales', 'Marcar canales')}
                            {canales.length > 0 && <button onClick={() => setCanales((x) => x.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                        </div>
                        {modo === 'canales' && <div className="text-muted">Clic sobre la cara donde va cada canal: sale perpendicular a ella.</div>}
                        <button id="llave-armar" disabled={!!ocupado || !medidasListas || borde.length < 3} onClick={() => void armar()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Armar la llave</button>
                    </div>
                )}

                {objetivo && eje && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">5 · Guías por etapa (carilla)</div>
                        <div className="text-muted">Una llave por paso, cada una con la ventana de lo que se talla en ese paso. Todas asientan sobre el objetivo sin tallar (en los vecinos) y se ponen de a una.</div>
                        {campo('ranura_largo_mm', 'Ancho de cada ventana', 'a lo largo de la arcada: el del diente')}
                        {([['incisal', 'Borde incisal'], ['division', 'División de la cara'], ['margen', 'Margen']] as const).map(([k, t]) => (
                            <div key={k} className="flex gap-1.5 items-center">
                                <span className="text-muted flex-1">{t}: {pe[k] ? 'marcado' : 'sin marcar'}</span>
                                <button id={`llave-etapa-${k}`} onClick={() => { setModo(modo === k ? null : k); setEtapas(null); }}
                                        className={`h-7 px-2 rounded-md border ${modo === k ? 'border-acento text-acento font-bold' : 'border-line'}`}>{modo === k ? 'Clic en el diente' : 'Marcar'}</button>
                            </div>
                        ))}
                        {(modo === 'incisal' || modo === 'division' || modo === 'margen') && <div className="text-muted">{modo === 'incisal' ? 'Clic en el borde incisal del diente.' : modo === 'division' ? 'Clic sobre la cara vestibular donde se separan los dos planos (más o menos la mitad).' : 'Clic sobre la cara vestibular a la altura del margen.'}</div>}
                        <div className="pt-1 text-muted font-semibold">Profundidad de cada etapa (las vacías no se hacen)</div>
                        {ETAPAS.map(({ k, etiqueta, ayuda }) => (
                            <div key={k} className="flex gap-1.5 items-center" title={ayuda}>
                                <span className="text-muted flex-1">{etiqueta}</span>
                                <input id={`llave-prof-${k}`} value={prof[k] ?? ''} placeholder="mm" onChange={(e) => { setProf((x) => ({ ...x, [k]: e.target.value })); setEtapas(null); }}
                                       className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                            </div>
                        ))}
                        <input id="llave-fuente-etapas" value={fuenteEtapas} placeholder="Fuente de las profundidades (material, protocolo)" onChange={(e) => { setFuenteEtapas(e.target.value); setEtapas(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        <button id="llave-armar-etapas" disabled={!!ocupado || !etapasListas || borde.length < 3} onClick={() => void armarEtapas()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Armar las guías</button>
                        {etapas?.guias && (
                            <div id="llave-etapas" className="space-y-1 tabular-nums text-[12px]">
                                <div className="font-semibold">{etapas.aprueba ? 'Las guías aprueban' : 'Alguna guía NO aprueba'}</div>
                                {etapas.guias.map((g, i) => (
                                    <div key={g.etapa} className={`flex gap-1.5 items-center p-1 rounded-md ${i === verGuia ? 'bg-app' : ''}`}>
                                        <button onClick={() => setVerGuia(i)} className="flex-1 text-left">
                                            Guía {g.orden}: {g.nombre} · {mm(g.profundidad_mm)}{g.reduccion_medida_mm != null ? ` · tallado ${mm(g.reduccion_medida_mm)}` : ''} · {g.cuerpos === 1 ? 'una pieza' : `${g.cuerpos} partes`}{g.numero ? ` · «${g.numero.texto}» grabado` : ' · sin número'}{g.estanca ? '' : ' · NO estanca'}{g.aprueba ? '' : ' · NO aprueba'}
                                        </button>
                                        <a href={archivoDelMotor(g.stl)} download className="text-acento font-bold">STL</a>
                                    </div>
                                ))}
                                {etapas.procedencia && <div className="text-muted">Método: {etapas.procedencia.referencia}</div>}
                            </div>
                        )}
                    </div>
                )}

                {ocupado && <div className="text-muted">{ocupado}</div>}
                {aviso.length > 0 && (
                    <div id="llave-avisos" className={`p-2 rounded-md border ${llave?.aprueba ? 'border-green-600' : 'border-amber-500'}`}>
                        {llave && <div className="font-semibold">{llave.aprueba ? 'La llave aprueba' : 'La llave NO aprueba'}</div>}
                        {aviso.map((a) => <div key={a} className="text-[12px] mt-1">· {a}</div>)}
                    </div>
                )}
                {llave && m && (
                    <div id="llave-medidas" className="p-3 rounded-xl bg-surface border border-line space-y-1 tabular-nums text-[12px]">
                        <div className="font-bold text-[13px]">Medido sobre la malla</div>
                        {llave.aprueba && <div className="font-semibold text-green-700">La llave aprueba</div>}
                        <div>Holgura: mediana {mm(m.holgura?.mediana_mm, 3)} · lo menos {mm(m.holgura?.min_mm, 3)}</div>
                        {m.ranuras.map((r, i) => (
                            <div key={i} className="pt-1">
                                <div className="font-semibold">Ranura {i + 1} ({r.tipo}, {r.lado}){r.corta ? '' : ': no corta la llave'}</div>
                                {r.reduccion && cara('Reducción oclusal o incisal', r.reduccion.oclusal)}
                                {r.reduccion && cara('Reducción axial', r.reduccion.axial)}
                            </div>
                        ))}
                        {m.canales.map((x, i) => (
                            <div key={`c${i}`} id={`llave-canal-${i}`}>Canal {i + 1}: {x.llega ? `tope a ${mm(x.tope_medido_mm)} de la cara · la fresa entra ${mm(x.profundidad_mm)}` : `la fresa no llega (la pared está a ${mm(x.pared_mm)})`}{x.libre ? '' : ' · no quedó libre'}</div>
                        ))}
                        {m.envuelve_el_borde_mm2 > 0 && <div className="text-muted">Donde el borde llega al borde del escaneo, la llave lo envuelve (la línea muestra el borde usado).</div>}
                        {m.descartado_mm3.length > 0 && <div className="text-muted">Descartado al recortar: {m.descartado_mm3.map((x) => x.toFixed(1).replace('.', ',')).join(', ')} mm³</div>}
                        <div>{llave.cuerpos === 1 ? 'Una sola pieza' : `${llave.cuerpos} partes`} · {llave.estanca ? 'estanca' : 'NO estanca'} · {llave.volumen_mm3.toFixed(0)} mm³</div>
                        {llave.stl && <a id="llave-stl" href={archivoDelMotor(llave.stl)} download className="text-acento font-bold">Descargar STL</a>}
                        <div className="text-muted">Medido por Motor/llave_reduccion.py. Con la sonda en la ranura se lee la reducción más la holgura.</div>
                    </div>
                )}
            </div>

            {guia && <GuiaTrabajo titulo="Llave de reducción" lecciones={LECCIONES_LLAVE} progreso={progreso} sugerido={pasoLlave(progreso)}
                                  onCerrar={() => setGuia(false)} />}

            <div className="flex-1 relative">
                {objetivo ? (
                    <LienzoCAD url={archivoDelMotor(objetivo.malla.archivo)} pieza={guiaVista ? archivoDelMotor(guiaVista.archivo) : llave?.archivo ? archivoDelMotor(llave.archivo) : null} margen={curva}
                               anclajes={modo === 'borde' ? borde : [...ranuras.map((r) => r.punto), ...canales, ...Object.values(pe).filter((x): x is number[] => !!x)]} onClic={modo ? clic : null} clicSoloEscaneo />
                ) : (
                    <CasoCAD angosta={false} carpeta={carpeta} onCarpeta={setCarpeta} catalogo={catalogo} error={errorCaso}
                             cargando={leyendo} subiendo={subiendo} abierta={null}
                             onCatalogar={() => void catalogar()} onSubir={(a) => void subir(a)}
                             onNuevo={() => { setCasoSubido(null); setCatalogo(null); setObjetivo(null); setTallada(null); }}
                             onAbrir={(p) => void abrir(p, 'objetivo')} />
                )}
            </div>
        </div>
    );
}
