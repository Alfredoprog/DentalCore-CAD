/**
 * LA PRÓTESIS TOTAL (`?pantalla=protesis`): del escaneo del reborde desdentado a la base con los dientes.
 *
 * 1. La arcada desdentada y si es superior o inferior.
 * 2. Eje y borde: el Motor los PROPONE (`protesis_propuesta`) y se confirman o se corrigen; el borde se puede marcar a mano.
 * 3. El montaje (`protesis_montaje`): las alturas del plano oclusal y cuánto van los anteriores por vestibular, tipeadas
 *    con su fuente. Los dientes quedan como el encerado de esta arcada.
 * 3b. Con las dos arcadas montadas, los posteriores en BLOQUE desde un juego (arriba y abajo engranados una vez): tres
 *    clics por lado sobre el reborde de abajo y el Motor los pone donde dice la estática (`protesis_juego_montar`); el
 *    bloque se corre entero (`protesis_juego_mover`) y el engranaje que esté en pantalla se guarda como juego.
 * 4. Removible, la base (`protesis_base`): espesor, mínimo, alivio y cuánto cubre la encía, con su fuente. O fija (sobre
 *    implantes), la encía del puente (`encia_puente`): cuánto del cuello cubre y la separación al reborde, con su fuente.
 *    La pantalla muestra lo que el Motor midió y sus avisos tal cual.
 */
import { useMemo, useState } from 'react';
import { VolverAlDiseno } from '../navegacion/pantallas';
import { archivoDelMotor, pedir, subirAlMotor, type Catalogo, type MallaAbierta, type PiezaCaso, type ProtesisBase, type ProtesisMontaje,
    type ProtesisPropuesta, type EnciaPuente, type ProtesisJuegos, type ProtesisJuegoMontado } from '../../motor';
import { CasoCAD } from '../diseno/CasoCAD';
import { LienzoCAD } from '../diseno/LienzoCAD';
import { BotonGuia, GuiaTrabajo, useGuiaAbierta } from '../tour/GuiaTrabajo';
import { LECCIONES_PROTESIS, pasoProtesis, type ProgresoProtesis } from '../tour/leccionesProtesis';

const archivo = (p: PiezaCaso) => p.ruta.split('/').pop() ?? p.ruta;
const num = (t: string) => Number(t.replace(',', '.'));
const lleno = (t: string) => t.trim() !== '' && Number.isFinite(num(t));
const mm = (x: number | null | undefined, d = 2) => (x == null ? '—' : `${x.toFixed(d).replace('.', ',')} mm`);

const MONTAJE = [
    { k: 'altura_anterior_mm', etiqueta: 'Plano oclusal sobre la cresta, adelante', ayuda: 'en la línea media: dónde quedan los bordes incisales' },
    { k: 'altura_posterior_mm', etiqueta: 'Plano oclusal sobre la cresta, atrás', ayuda: 'donde termina el último diente' },
    { k: 'adelante_anterior_mm', etiqueta: 'Anteriores por vestibular de la cresta', ayuda: 'centrales, laterales y caninos (0 = sobre la cresta)' },
] as const;
const BASE = [
    { k: 'espesor_mm', etiqueta: 'Espesor de la base', ayuda: 'sobre el reborde' },
    { k: 'espesor_minimo_mm', etiqueta: 'Mínimo del material', ayuda: 'por debajo de esto no aprueba (también debajo de cada diente)' },
    { k: 'alivio_mm', etiqueta: 'Alivio', ayuda: 'espacio entre el reborde y el intradós (0 = copia el reborde)' },
    { k: 'encia_cervical_mm', etiqueta: 'Encía sobre el cuello del diente', ayuda: 'cuánto del diente queda adentro de la encía' },
] as const;
const PD = [
    { k: 'profundidad_mm', etiqueta: 'Profundidad del post-dam', ayuda: 'cuánto se hunde en el paladar blando, en la línea' },
    { k: 'ancho_mm', etiqueta: 'Ancho del post-dam', ayuda: 'de adelante hacia atrás; el perfil baja a cero en los bordes' },
] as const;
const ALIVIO = [
    { k: 'alivio_mm', etiqueta: 'Alivio de las zonas', ayuda: 'cuánto más se separa la base del tejido, adentro de cada zona' },
    { k: 'rampa_mm', etiqueta: 'Rampa desde el contorno', ayuda: 'en cuánto sube desde el borde de la zona (0 = escalón)' },
] as const;
/** Los tres clics de cada lado del juego, en orden, sobre el reborde de abajo. */
const CLICS_JUEGO = [
    ['derecho', 'premolar', 'Derecho del paciente: dónde va el 4 (en la prolongación del frenillo, sobre la cresta)'],
    ['derecho', 'borde_retromolar', 'Derecho: el borde mesial del cojinete retromolar (hasta ahí, nada)'],
    ['derecho', 'retromolar', 'Derecho: el centro del cojinete retromolar'],
    ['izquierdo', 'premolar', 'Izquierdo del paciente: dónde va el 4'],
    ['izquierdo', 'borde_retromolar', 'Izquierdo: el borde mesial del cojinete retromolar'],
    ['izquierdo', 'retromolar', 'Izquierdo: el centro del cojinete retromolar'],
] as const;
const ENCIA = [
    { k: 'cubre_mm', etiqueta: 'Encía sobre el cuello del diente', ayuda: 'cuánto del diente queda adentro de la encía rosa' },
    { k: 'separacion_mm', etiqueta: 'Separación al reborde', ayuda: '0 = apoya; más, deja el espacio para higienizar' },
] as const;

export function PantallaProtesis() {
    const [carpeta, setCarpeta] = useState(() => localStorage.getItem('cad.carpeta') ?? '');
    const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
    const [errorCaso, setErrorCaso] = useState<string | null>(null);
    const [leyendo, setLeyendo] = useState(false);
    const [subiendo, setSubiendo] = useState<string | null>(null);
    const [casoSubido, setCasoSubido] = useState<string | null>(null);
    const [arcada, setArcada] = useState<{ pieza: PiezaCaso; malla: MallaAbierta } | null>(null);
    const [cual, setCual] = useState<'superior' | 'inferior'>('superior');
    const [vestibular, setVestibular] = useState('');
    const [lingual, setLingual] = useState('');
    const [eje, setEje] = useState<[number, number, number] | null>(null);
    const [borde, setBorde] = useState<number[][]>([]);
    const [marcando, setMarcando] = useState(false);
    const [cresta, setCresta] = useState<number[][]>([]);
    const [marcandoCresta, setMarcandoCresta] = useState(false);
    const [postDam, setPostDam] = useState<number[][]>([]);
    const [marcandoPd, setMarcandoPd] = useState(false);
    const [cpd, setCpd] = useState<Record<string, string>>({});
    const [fuentePd, setFuentePd] = useState('');
    const [zonas, setZonas] = useState<number[][][]>([]);
    const [zona, setZona] = useState<number[][]>([]);
    const [marcandoZona, setMarcandoZona] = useState(false);
    const [cal, setCal] = useState<Record<string, string>>({});
    const [fuenteAl, setFuenteAl] = useState('');
    const [cm, setCm] = useState<Record<string, string>>({});
    const [fuenteM, setFuenteM] = useState('');
    const [radioCurva, setRadioCurva] = useState('');
    /** Las arcadas ya montadas en esta sesión (para montar la otra CONTRA sus dientes) y a cuánto de ellos queda cada
     * diente: con eso, cada diente sube o baja por la normal del plano hasta los de enfrente. */
    const [montadas, setMontadas] = useState<{ malla: string; cual: 'superior' | 'inferior' }[]>([]);
    const [contraMalla, setContraMalla] = useState('');
    const [contacto, setContacto] = useState('');
    const [cb, setCb] = useState<Record<string, string>>({});
    const [fuenteB, setFuenteB] = useState('');
    const [ocupado, setOcupado] = useState<string | null>(null);
    const [aviso, setAviso] = useState<string[]>([]);
    const [montaje, setMontaje] = useState<ProtesisMontaje | null>(null);
    const [base, setBase] = useState<ProtesisBase | null>(null);
    const [fija, setFija] = useState(false);
    const [ce, setCe] = useState<Record<string, string>>({});
    const [fuenteE, setFuenteE] = useState('');
    const [encia, setEncia] = useState<EnciaPuente | null>(null);
    const [juegos, setJuegos] = useState<ProtesisJuegos['juegos'] | null>(null);
    const [juego, setJuego] = useState('');
    const [clicsJuego, setClicsJuego] = useState<number[][]>([]);
    const [marcandoJuego, setMarcandoJuego] = useState(false);
    const [juegoPuesto, setJuegoPuesto] = useState<ProtesisJuegoMontado | null>(null);
    const [mov, setMov] = useState<Record<string, string>>({});
    const [ladoMov, setLadoMov] = useState<'derecho' | 'izquierdo'>('derecho');
    const [nombreJuego, setNombreJuego] = useState('');
    const [autorJuego, setAutorJuego] = useState('');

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
        setEje(null); setBorde([]); setCresta([]); setMarcandoCresta(false); setPostDam([]); setMarcandoPd(false); setZonas([]); setZona([]); setMarcandoZona(false); setMontaje(null); setBase(null); setEncia(null); setAviso([]);
        setClicsJuego([]); setMarcandoJuego(false); setJuegoPuesto(null);
    };
    // la cresta marcada a mano (si la automática se niega): de un extremo de atrás al otro, pasando por adelante
    const crestaMarcada = cresta.length >= 4 ? { cresta_marcada: cresta } : {};
    const proponer = async () => {
        if (!arcada) return;
        setOcupado('Buscando la cresta y proponiendo el borde…'); setBase(null);
        const r = await pedir<ProtesisPropuesta>('protesis_propuesta', {
            malla: arcada.malla.malla, arcada: cual, eje: eje ?? undefined, vestibular_mm: num(vestibular),
            ...(cual === 'inferior' ? { lingual_mm: num(lingual) } : {}), ...crestaMarcada,
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.aprueba && r.resultado.eje && r.resultado.borde) { setEje(r.resultado.eje); setBorde(r.resultado.borde); setMarcando(false); setMarcandoCresta(false); }
    };
    const montar = async () => {
        if (!arcada || !eje) return;
        setOcupado('Montando los dientes sobre la cresta, uno contra otro…'); setBase(null); setEncia(null);
        const cotas: Record<string, unknown> = { fuente: fuenteM };
        for (const { k } of MONTAJE) cotas[k] = num(cm[k] ?? '');
        if (lleno(radioCurva)) cotas.radio_compensacion_mm = num(radioCurva);
        const contra = contraMalla && lleno(contacto) ? contraMalla : null;
        if (contra) cotas.contacto_antagonista_mm = num(contacto);
        const r = await pedir<ProtesisMontaje>('protesis_montaje', { malla: arcada.malla.malla, arcada: cual, eje, cotas, ...crestaMarcada,
            ...(contra ? { antagonista: contra } : {}) });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.archivo) {
            setMontaje(r.resultado);
            const m = arcada.malla.malla;
            setMontadas((x) => [...x.filter((y) => y.malla !== m), { malla: m, cual }]);
        }
    };
    const armarBase = async () => {
        if (!arcada || !eje) return;
        setOcupado('Armando la base con la encía (alrededor de un minuto)…');
        const cotas: Record<string, unknown> = { fuente: fuenteB };
        for (const { k } of BASE) cotas[k] = num(cb[k] ?? '');
        if (lleno(cb.papila_mm ?? '')) cotas.papila_mm = num(cb.papila_mm ?? '');
        if (lleno(cb.eminencia_mm ?? '')) cotas.eminencia_mm = num(cb.eminencia_mm ?? '');
        if (lleno(cb.depresion_mm ?? '')) cotas.depresion_mm = num(cb.depresion_mm ?? '');
        const pd = postDam.length >= 2
            ? { post_dam: { linea: postDam, profundidad_mm: num(cpd.profundidad_mm ?? ''), ancho_mm: num(cpd.ancho_mm ?? ''), fuente: fuentePd } }
            : {};
        const al = zonas.length
            ? { alivios: zonas.map((c) => ({ contorno: c, alivio_mm: num(cal.alivio_mm ?? ''), rampa_mm: num(cal.rampa_mm ?? ''), fuente: fuenteAl })) }
            : {};
        const r = await pedir<ProtesisBase>('protesis_base', { malla: arcada.malla.malla, eje, borde, cotas, ...pd, ...al });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.archivo) setBase(r.resultado);
    };

    const armarEncia = async () => {
        if (!arcada || !eje) return;
        setOcupado('Armando la encía del puente (alrededor de un minuto)…');
        const cotas: Record<string, unknown> = { fuente: fuenteE };
        for (const { k } of ENCIA) cotas[k] = num(ce[k] ?? '');
        if (lleno(ce.papila_mm ?? '')) cotas.papila_mm = num(ce.papila_mm ?? '');
        if (lleno(ce.eminencia_mm ?? '')) cotas.eminencia_mm = num(ce.eminencia_mm ?? '');
        if (lleno(ce.depresion_mm ?? '')) cotas.depresion_mm = num(ce.depresion_mm ?? '');
        const r = await pedir<EnciaPuente>('encia_puente', { malla: arcada.malla.malla, eje, cotas });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.archivo) setEncia(r.resultado);
    };

    // el juego posterior: la inferior es la que está abierta y la superior, la montada en esta sesión
    const superiorMontada = montadas.find((m) => m.cual === 'superior')?.malla;
    const parJuego = arcada && cual === 'inferior' && montaje && superiorMontada
        ? { inferior: arcada.malla.malla, superior: superiorMontada } : null;
    const leerJuegos = async () => {
        const r = await pedir<ProtesisJuegos>('protesis_juegos', {});
        if (r.ok) { setJuegos(r.resultado.juegos); if (!juego && r.resultado.juegos[0]) setJuego(r.resultado.juegos[0].archivo); }
        else setAviso([r.error]);
    };
    const alVerseLaInferior = (archivos?: { inferior: string }) => {
        if (archivos && montaje) setMontaje({ ...montaje, archivo: archivos.inferior });
    };
    const ponerJuego = async () => {
        if (!parJuego || clicsJuego.length < CLICS_JUEGO.length) return;
        const clics: Record<string, Record<string, number[]>> = {};
        CLICS_JUEGO.forEach(([lado, k], i) => { clics[lado] = { ...clics[lado], [k]: clicsJuego[i] }; });
        setOcupado('Poniendo los posteriores en bloque…'); setBase(null);
        const r = await pedir<ProtesisJuegoMontado>('protesis_juego_montar', { ...parJuego, juego, clics });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.archivos) { setJuegoPuesto(r.resultado); alVerseLaInferior(r.resultado.archivos); setMarcandoJuego(false); }
    };
    const moverBloque = async () => {
        if (!parJuego) return;
        setOcupado('Moviendo el bloque…'); setBase(null);
        const r = await pedir<ProtesisJuegoMontado>('protesis_juego_mover', { ...parJuego, lado: ladoMov,
            mesial_mm: num(mov.mesial_mm || '0'), vestibular_mm: num(mov.vestibular_mm || '0'), giro_grados: num(mov.giro_grados || '0') });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        alVerseLaInferior(r.resultado.archivos);
    };
    const guardarJuego = async () => {
        if (!parJuego) return;
        setOcupado('Guardando el juego…');
        const r = await pedir<{ aprueba: boolean; avisos: string[]; archivo?: string }>('protesis_juego_guardar',
            { ...parJuego, nombre: nombreJuego, autor: autorJuego });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos.length ? r.resultado.avisos : r.resultado.archivo ? [`Juego guardado: ${r.resultado.archivo}`] : []);
        if (r.resultado.archivo) { setJuego(r.resultado.archivo); void leerJuegos(); }
    };

    const montajeListo = MONTAJE.every(({ k }) => lleno(cm[k] ?? '')) && fuenteM.trim() !== '';
    const baseLista = BASE.every(({ k }) => lleno(cb[k] ?? '')) && fuenteB.trim() !== ''
        && (postDam.length < 2 || (PD.every(({ k }) => lleno(cpd[k] ?? '')) && fuentePd.trim() !== ''))
        && (!zonas.length || (ALIVIO.every(({ k }) => lleno(cal[k] ?? '')) && fuenteAl.trim() !== ''));
    const apagarMarcas = () => { setMarcando(false); setMarcandoCresta(false); setMarcandoPd(false); setMarcandoZona(false); setMarcandoJuego(false); };
    const enciaLista = ENCIA.every(({ k }) => lleno(ce[k] ?? '')) && fuenteE.trim() !== '';
    const hecha = fija ? encia : base;
    const [guia, setGuia] = useGuiaAbierta('protesis');
    const progreso: ProgresoProtesis = {
        archivos: piezas.length > 0, arcada: !!arcada, eje: !!eje, puntosBorde: borde.length, montada: !!montaje,
        montajeAprueba: !!montaje?.aprueba, base: !!hecha, aprueba: !!hecha?.aprueba,
    };
    const curva = borde.length > 1 ? [...borde, borde[0]] : null;
    const campo = (id: string, valor: string, set: (v: string) => void, etiqueta: string, ayuda: string) => (
        <div key={id} className="flex gap-1.5 items-center" title={ayuda}>
            <span className="text-muted flex-1">{etiqueta}</span>
            <input id={id} value={valor} placeholder="mm" onChange={(e) => set(e.target.value)}
                   className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
        </div>
    );

    return (
        <div className="h-screen flex bg-app text-ink text-[13px]">
            <div className="w-[360px] shrink-0 p-4 space-y-3 overflow-auto border-r border-line">
                <VolverAlDiseno actual="protesis" />
                <div className="flex items-center gap-2">
                    <div className="flex-1 font-extrabold text-[16px]">Prótesis total</div>
                    <BotonGuia abierta={guia} onClick={() => setGuia(!guia)} />
                </div>
                {!arcada && <div className="text-muted">Elegí el escaneo del reborde desdentado (la arcada sin dientes que va a llevar la prótesis).</div>}

                {arcada && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">1 · Arcada</div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted truncate flex-1" title={arcada.pieza.ruta}>{archivo(arcada.pieza)}</span>
                            <button onClick={() => { setArcada(null); setMontaje(null); setBase(null); }} className="h-7 px-2 rounded-md border border-line">Cambiar</button>
                        </div>
                        <select id="protesis-arcada" value={cual} onChange={(e) => { setCual(e.target.value as 'superior' | 'inferior'); setBorde([]); setMontaje(null); setBase(null); }}
                                className="w-full h-7 rounded-md bg-app border border-line px-1">
                            <option value="superior">Superior (cubre el paladar)</option>
                            <option value="inferior">Inferior (herradura)</option>
                        </select>
                    </div>
                )}

                {arcada && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">2 · Eje y borde</div>
                        {campo('protesis-vestibular', vestibular, setVestibular, 'Borde por fuera de la cresta', 'hasta dónde baja la base por vestibular, medido en planta desde la cresta')}
                        {cual === 'inferior' && campo('protesis-lingual', lingual, setLingual, 'Borde por dentro de la cresta', 'por lingual, en planta desde la cresta')}
                        <button id="protesis-proponer" disabled={!!ocupado || !lleno(vestibular) || (cual === 'inferior' && !lleno(lingual))} onClick={() => void proponer()}
                                className="w-full h-7 rounded-md bg-acento text-white font-bold disabled:opacity-50">Proponer</button>
                        {eje && (
                            <div className="flex gap-1.5 items-center">
                                <span className="tabular-nums text-muted truncate">Eje ({eje.map((x) => x.toFixed(2)).join(', ')})</span>
                                <button onClick={() => setEje([-eje[0], -eje[1], -eje[2]] as [number, number, number])} className="ml-auto h-7 px-2 rounded-md border border-line">Invertir</button>
                            </div>
                        )}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Borde: {borde.length ? `${borde.length} puntos` : 'sin marcar'}</span>
                            <button id="protesis-marcar" onClick={() => { if (!marcando) { apagarMarcas(); setBorde([]); } setMarcando(!marcando); setBase(null); }}
                                    className={`ml-auto h-7 px-2 rounded-md border ${marcando ? 'border-acento text-acento font-bold' : 'border-line'}`}>{marcando ? 'Listo' : 'Marcar a mano'}</button>
                            {marcando && borde.length > 0 && <button onClick={() => setBorde((b) => b.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                        </div>
                        {marcando && <div className="text-muted">Clic sobre el escaneo, en orden, por el fondo del vestíbulo (y atrás, por el post-dam): el borde se cierra solo.</div>}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Cresta: {cresta.length ? `${cresta.length} puntos marcados` : 'automática'}</span>
                            <button id="protesis-marcar-cresta" title="Si la cresta no se encuentra sola (o sale mal), se marca a mano y la propuesta y el montaje la usan"
                                    onClick={() => { if (!marcandoCresta) { apagarMarcas(); setCresta([]); } setMarcandoCresta(!marcandoCresta); setBase(null); }}
                                    className={`ml-auto h-7 px-2 rounded-md border ${marcandoCresta ? 'border-acento text-acento font-bold' : 'border-line'}`}>{marcandoCresta ? 'Listo' : 'Marcar la cresta'}</button>
                            {marcandoCresta && cresta.length > 0 && <button onClick={() => setCresta((c) => c.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                            {!marcandoCresta && cresta.length > 0 && <button onClick={() => setCresta([])} className="h-7 px-2 rounded-md border border-line">Automática</button>}
                        </div>
                        {marcandoCresta && <div className="text-muted">Clic sobre lo más alto del reborde, en orden, de un extremo de atrás al otro pasando por adelante (al menos 4 puntos); después, «Proponer».</div>}
                    </div>
                )}

                {arcada && eje && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">3 · Montaje de los dientes</div>
                        <div className="text-muted">Dependen del paciente (labio, dimensión vertical, reabsorción): sin valores por defecto.</div>
                        {MONTAJE.map(({ k, etiqueta, ayuda }) => campo(`protesis-${k}`, cm[k] ?? '', (v) => setCm((c) => ({ ...c, [k]: v })), etiqueta, ayuda))}
                        {campo('protesis-radio-curva', radioCurva, setRadioCurva, 'Radio de la curva de compensación (opcional)', 'vacío = plano; con un radio, las puntas van sobre una esfera (Spee y Wilson) y cada diente se inclina hacia su centro')}
                        {montadas.some((m) => m.cual !== cual) && (
                            <div id="protesis-contra" className="space-y-1 rounded-lg border border-line p-2">
                                <div className="font-semibold">Contra los dientes de enfrente (opcional)</div>
                                <div className="text-muted">Los dos escaneos tienen que estar en su relación (la del registro de mordida). Cada diente sube o baja por la normal del plano hasta quedar a esa distancia de los de enfrente; el que no los alcanza (un anterior con resalte) queda en el plano y se dice.</div>
                                <select id="protesis-contra-malla" value={contraMalla} onChange={(e) => setContraMalla(e.target.value)}
                                        className="w-full h-7 rounded-md bg-app border border-line px-1.5">
                                    <option value="">No: sólo el plano</option>
                                    {montadas.filter((m) => m.cual !== cual).map((m) => <option key={m.malla} value={m.malla}>La {m.cual} montada ({m.malla})</option>)}
                                </select>
                                {contraMalla && campo('protesis-contacto', contacto, setContacto, 'A cuánto de los de enfrente (mm)', 'la distancia de contacto de cada diente; va con la fuente de abajo')}
                            </div>
                        )}
                        <input id="protesis-fuente-montaje" value={fuenteM} placeholder="Fuente (registro del paciente, rodete, literatura…)" onChange={(e) => setFuenteM(e.target.value)}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        <button id="protesis-montar" disabled={!!ocupado || !montajeListo} onClick={() => void montar()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Montar los dientes</button>
                        {montaje && (
                            <div id="protesis-montaje-medido" className="text-[12px] tabular-nums space-y-0.5">
                                {montaje.esfera
                                    ? <div>{montaje.piezas.length} dientes, las puntas sobre la esfera de {mm(montaje.esfera.radio_mm, 0)} (máx. {mm(Math.max(...montaje.piezas.map((p) => Math.abs(p.punta_a_la_esfera_mm ?? 0))), 3)}); del plano, hasta {mm(Math.max(...montaje.piezas.map((p) => Math.abs(p.punta_al_plano_mm))), 2)}</div>
                                    : <div>{montaje.piezas.length} dientes, las puntas sobre el plano (máx. {mm(Math.max(...montaje.piezas.map((p) => Math.abs(p.punta_al_plano_mm))), 3)})</div>}
                                {montaje.piezas.some((p) => p.antagonista) && (
                                    <div id="protesis-contra-medido">Contra los de enfrente: {montaje.piezas.filter((p) => p.antagonista?.en_contacto).length} de {montaje.piezas.length} en contacto{montaje.piezas.some((p) => p.antagonista?.en_contacto) && <> (a {mm(Math.min(...montaje.piezas.filter((p) => p.antagonista?.en_contacto).map((p) => p.antagonista!.separacion_mm)), 2)}–{mm(Math.max(...montaje.piezas.filter((p) => p.antagonista?.en_contacto).map((p) => p.antagonista!.separacion_mm)), 2)})</>}; corridos hasta {mm(Math.max(...montaje.piezas.map((p) => Math.abs(p.antagonista?.corrido_mm ?? 0))), 1)} desde el plano</div>
                                )}
                                <div>Entre vecinos: separación máx. {mm(Math.max(...montaje.vecinas.map((v) => v.separacion_mm)), 3)}</div>
                                <div className="text-muted">Para correr o girar un diente: pantalla «Encerado diagnóstico», con esta misma arcada (los dientes quedan como su encerado).</div>
                            </div>
                        )}
                    </div>
                )}

                {parJuego && (
                    <div id="protesis-juego" className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">3b · Posteriores en bloque (juego)</div>
                        <div className="text-muted">Arriba y abajo engranados una vez, puestos juntos por lado: el 6 de abajo sobre lo más profundo del reborde, la fisura sobre la línea del 4 al cojinete y nada detrás de la línea de stop (22,5°). Reemplaza los posteriores de las dos arcadas.</div>
                        <div className="flex gap-1.5 items-center">
                            <select id="protesis-juego-cual" value={juego} onChange={(e) => setJuego(e.target.value)} onFocus={() => { if (!juegos) void leerJuegos(); }}
                                    className="flex-1 h-7 rounded-md bg-app border border-line px-1">
                                {!juegos?.length && <option value="">{juegos ? 'Ningún juego guardado todavía' : 'Elegir un juego…'}</option>}
                                {juegos?.map((j) => <option key={j.archivo} value={j.archivo}>{j.nombre} · {j.autor}</option>)}
                            </select>
                            <button onClick={() => void leerJuegos()} className="h-7 px-2 rounded-md border border-line">Actualizar</button>
                        </div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted flex-1">Clics: {clicsJuego.length} de {CLICS_JUEGO.length}</span>
                            <button id="protesis-juego-marcar" onClick={() => { if (!marcandoJuego) { apagarMarcas(); setClicsJuego([]); } setMarcandoJuego(!marcandoJuego); }}
                                    className={`h-7 px-2 rounded-md border ${marcandoJuego ? 'border-acento text-acento font-bold' : 'border-line'}`}>{marcandoJuego ? 'Listo' : 'Marcar'}</button>
                            {marcandoJuego && clicsJuego.length > 0 && <button onClick={() => setClicsJuego((c) => c.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>}
                        </div>
                        {marcandoJuego && clicsJuego.length < CLICS_JUEGO.length && <div className="text-acento">Clic {clicsJuego.length + 1}: {CLICS_JUEGO[clicsJuego.length][2]}</div>}
                        <button id="protesis-juego-poner" disabled={!!ocupado || !juego || clicsJuego.length < CLICS_JUEGO.length} onClick={() => void ponerJuego()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Poner el juego</button>
                        {juegoPuesto?.estatica && (
                            <div id="protesis-juego-medido" className="text-[12px] tabular-nums space-y-0.5">
                                {Object.entries(juegoPuesto.estatica).map(([l, e]) => (
                                    <div key={l}>{l === 'derecho' ? 'Derecho' : 'Izquierdo'}: reborde a {mm(e.profundidad_mm, 1)} del plano en lo más profundo · stop a {mm(e.stop_mm, 1)} del 6 ({e.stop_por_angulo ? '22,5°' : 'borde del cojinete'}){e.sin_7 ? ' · sin 7' : ''}</div>
                                ))}
                                {juegoPuesto.pasos_3_4?.map((p) => <div key={p.piezas.join('-')}>{p.piezas.join('-')}: {p.solape_mm3 > 0.001 ? `se meten ${p.solape_mm3.toFixed(1).replace('.', ',')} mm³` : `a ${mm(p.separacion_mm)}`}</div>)}
                                {juegoPuesto.procedencia && <div className="text-muted">Juego «{juegoPuesto.procedencia.juego}» de {juegoPuesto.procedencia.autor}. {juegoPuesto.procedencia.fuente}</div>}
                            </div>
                        )}
                        <div className="space-y-1 rounded-lg border border-line p-2">
                            <div className="font-semibold">Mover un bloque (arriba y abajo juntos)</div>
                            <select id="protesis-juego-lado" value={ladoMov} onChange={(e) => setLadoMov(e.target.value as 'derecho' | 'izquierdo')}
                                    className="w-full h-7 rounded-md bg-app border border-line px-1">
                                <option value="derecho">Lado derecho del paciente</option>
                                <option value="izquierdo">Lado izquierdo del paciente</option>
                            </select>
                            {([['mesial_mm', 'Hacia mesial (mm; − distal)'], ['vestibular_mm', 'Hacia vestibular (mm; − lingual)'], ['giro_grados', 'Giro sobre el plano (°)']] as const)
                                .map(([k, t]) => campo(`protesis-juego-${k}`, mov[k] ?? '', (v) => setMov((m) => ({ ...m, [k]: v })), t, 'el bloque entero, por el centro del 6 de abajo'))}
                            <button id="protesis-juego-mover" disabled={!!ocupado} onClick={() => void moverBloque()} className="w-full h-7 rounded-md border border-line font-bold">Mover</button>
                        </div>
                        <div className="space-y-1 rounded-lg border border-line p-2">
                            <div className="font-semibold">Guardar este engranaje como juego</div>
                            <div className="text-muted">Los posteriores que están ahora arriba y abajo (engranados en «Encerado diagnóstico»), del 4 al 6 o al 7, sin esculpir.</div>
                            <input id="protesis-juego-nombre" value={nombreJuego} placeholder="Nombre" onChange={(e) => setNombreJuego(e.target.value)}
                                   className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                            <input id="protesis-juego-autor" value={autorJuego} placeholder="Quién lo engranó y con qué criterio" onChange={(e) => setAutorJuego(e.target.value)}
                                   className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                            <button id="protesis-juego-guardar" disabled={!!ocupado || !nombreJuego.trim() || !autorJuego.trim()} onClick={() => void guardarJuego()}
                                    className="w-full h-7 rounded-md border border-line font-bold disabled:opacity-50">Guardar juego</button>
                        </div>
                    </div>
                )}

                {arcada && montaje && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">4 · {fija ? 'Encía del puente (fija)' : 'Base y encía (removible)'}</div>
                        <div className="flex gap-1">
                            {([[false, 'Removible', 'protesis-removible'], [true, 'Fija, sobre implantes', 'protesis-fija']] as const).map(([v, t, id]) => (
                                <button key={id} id={id} onClick={() => { setFija(v); setAviso([]); }}
                                        className={`flex-1 h-7 rounded-md border ${fija === v ? 'border-acento text-acento font-bold' : 'border-line'}`}>{t}</button>
                            ))}
                        </div>
                        {fija ? (<>
                            <div className="text-muted">La encía rosa de un puente que repone también el tejido perdido: llena las troneras y llega al reborde.</div>
                            {ENCIA.map(({ k, etiqueta, ayuda }) => campo(`protesis-${k}`, ce[k] ?? '', (v) => setCe((c) => ({ ...c, [k]: v })), etiqueta, ayuda))}
                            {campo('protesis-papila_mm', ce.papila_mm ?? '', (v) => setCe((c) => ({ ...c, papila_mm: v })), 'Papila (opcional)',
                                   'festoneado: cuánto sube la encía entre diente y diente sobre la línea del medio; vacío = línea recta')}
                            {campo('protesis-eminencia_mm', ce.eminencia_mm ?? '', (v) => setCe((c) => ({ ...c, eminencia_mm: v })), 'Eminencia de las raíces (opcional)',
                                   'cuánto sobresale cada raíz por vestibular, a mitad de camino al reborde; vacío = sin eminencias')}
                            {campo('protesis-depresion_mm', ce.depresion_mm ?? '', (v) => setCe((c) => ({ ...c, depresion_mm: v })), 'Depresión entre las raíces (opcional)',
                                   'cuánto se hunde la tronera por vestibular entre dos raíces, a mitad de camino al reborde; vacío = sin depresiones')}
                            <input id="protesis-fuente-encia" value={fuenteE} placeholder="Fuente (protocolo del laboratorio, literatura…)" onChange={(e) => setFuenteE(e.target.value)}
                                   className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                            <button id="protesis-encia" disabled={!!ocupado || !enciaLista} onClick={() => void armarEncia()}
                                    className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Armar la encía</button>
                        </>) : (<>
                        {BASE.map(({ k, etiqueta, ayuda }) => campo(`protesis-${k}`, cb[k] ?? '', (v) => setCb((c) => ({ ...c, [k]: v })), etiqueta, ayuda))}
                        {campo('protesis-base-papila_mm', cb.papila_mm ?? '', (v) => setCb((c) => ({ ...c, papila_mm: v })), 'Papila (opcional)',
                               'festoneado: cuánto sube la encía entre diente y diente sobre la línea del medio; vacío = borde recto')}
                        {campo('protesis-base-eminencia_mm', cb.eminencia_mm ?? '', (v) => setCb((c) => ({ ...c, eminencia_mm: v })), 'Eminencia de las raíces (opcional)',
                               'cuánto sobresale cada raíz por vestibular, a mitad de camino a la vertiente del reborde; vacío = sin eminencias')}
                        {campo('protesis-base-depresion_mm', cb.depresion_mm ?? '', (v) => setCb((c) => ({ ...c, depresion_mm: v })), 'Depresión entre las raíces (opcional)',
                               'cuánto se hunde la tronera por vestibular entre dos raíces, a mitad de camino a la vertiente del reborde; vacío = sin depresiones')}
                        <input id="protesis-fuente-base" value={fuenteB} placeholder="Fuente (IFU de la resina de base, literatura…)" onChange={(e) => setFuenteB(e.target.value)}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        {cual === 'superior' && (<>
                            <div className="flex items-center gap-1.5 pt-1">
                                <span className="text-muted">Post-dam: {postDam.length ? `${postDam.length} puntos` : 'sin marcar (opcional)'}</span>
                                <button id="protesis-marcar-postdam" title="El cierre palatino posterior: un cordón hundido en el paladar blando, por la línea de vibración"
                                        onClick={() => { if (!marcandoPd) { apagarMarcas(); setPostDam([]); } setMarcandoPd(!marcandoPd); setBase(null); }}
                                        className={`ml-auto h-7 px-2 rounded-md border ${marcandoPd ? 'border-acento text-acento font-bold' : 'border-line'}`}>{marcandoPd ? 'Listo' : 'Marcar el post-dam'}</button>
                                {postDam.length > 0 && <button onClick={() => setPostDam((c) => (marcandoPd ? c.slice(0, -1) : []))} className="h-7 px-2 rounded-md border border-line">{marcandoPd ? 'Deshacer' : 'Sacar'}</button>}
                            </div>
                            {marcandoPd && <div className="text-muted">Clic sobre el paladar, por la línea de vibración, de una escotadura hamular a la otra (adentro del borde de la base).</div>}
                            {postDam.length >= 2 && (<>
                                {PD.map(({ k, etiqueta, ayuda }) => campo(`protesis-pd-${k}`, cpd[k] ?? '', (v) => setCpd((c) => ({ ...c, [k]: v })), etiqueta, ayuda))}
                                <input id="protesis-fuente-postdam" value={fuentePd} placeholder="Fuente (compresibilidad del paciente, literatura…)" onChange={(e) => setFuentePd(e.target.value)}
                                       className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                            </>)}
                        </>)}
                        <div className="flex items-center gap-1.5 pt-1">
                            <span className="text-muted">Zonas de alivio: {zonas.length || 'ninguna (opcional)'}</span>
                            <button id="protesis-marcar-alivio" title="Papila incisiva, rafe o torus (palatino o mandibular): adentro del contorno la base se separa más del tejido"
                                    onClick={() => {
                                        if (marcandoZona) { if (zona.length >= 3) setZonas((z) => [...z, zona]); setZona([]); setMarcandoZona(false); }
                                        else { apagarMarcas(); setZona([]); setMarcandoZona(true); }
                                        setBase(null);
                                    }}
                                    className={`ml-auto h-7 px-2 rounded-md border ${marcandoZona ? 'border-acento text-acento font-bold' : 'border-line'}`}>{marcandoZona ? 'Listo' : 'Marcar una zona'}</button>
                            {(marcandoZona ? zona.length > 0 : zonas.length > 0) && <button onClick={() => (marcandoZona ? setZona((c) => c.slice(0, -1)) : setZonas([]))} className="h-7 px-2 rounded-md border border-line">{marcandoZona ? 'Deshacer' : 'Sacar'}</button>}
                        </div>
                        {marcandoZona && <div className="text-muted">Clic alrededor de la zona (papila, rafe o torus), dando la vuelta, al menos 3 puntos; «Listo» la guarda.</div>}
                        {zonas.length > 0 && (<>
                            {ALIVIO.map(({ k, etiqueta, ayuda }) => campo(`protesis-al-${k}`, cal[k] ?? '', (v) => setCal((c) => ({ ...c, [k]: v })), etiqueta, ayuda))}
                            <input id="protesis-fuente-alivio" value={fuenteAl} placeholder="Fuente del alivio (literatura, protocolo…)" onChange={(e) => setFuenteAl(e.target.value)}
                                   className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        </>)}
                        <button id="protesis-base" disabled={!!ocupado || !baseLista || borde.length < 3} onClick={() => void armarBase()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Armar la base</button>
                        </>)}
                    </div>
                )}

                {ocupado && <div className="text-muted">{ocupado}</div>}
                {aviso.length > 0 && (
                    <div id="protesis-avisos" className={`p-2 rounded-md border ${hecha?.aprueba ? 'border-green-600' : 'border-amber-500'}`}>
                        {hecha && <div className="font-semibold">{hecha.aprueba ? 'La prótesis aprueba' : 'La prótesis NO aprueba'}</div>}
                        {aviso.map((a) => <div key={a} className="text-[12px] mt-1">· {a}</div>)}
                    </div>
                )}
                {fija && encia && (
                    <div id="protesis-medidas-encia" className="p-3 rounded-xl bg-surface border border-line space-y-1 tabular-nums text-[12px]">
                        <div className="font-bold text-[13px]">Medido sobre la malla</div>
                        <div>Encía sobre el cuello: {mm(Math.min(...encia.medido.piezas.map((p) => p.encia_sobre_el_cuello_mm)))} a {mm(Math.max(...encia.medido.piezas.map((p) => p.encia_sobre_el_cuello_mm)))}</div>
                        {encia.medido.papilas.length > 0 && <div id="protesis-papilas">Papilas: suben {mm(Math.min(...encia.medido.papilas.map((p) => p.sube_mm)))} a {mm(Math.max(...encia.medido.papilas.map((p) => p.sube_mm)))} sobre la línea de la encía, en {encia.medido.papilas.length} troneras</div>}
                        {Object.keys(encia.medido.depresiones ?? {}).length > 0 && <div id="protesis-depresiones">Depresiones: se hunden {mm(Math.min(...Object.values(encia.medido.depresiones).map((d) => d ?? 0)))} a {mm(Math.max(...Object.values(encia.medido.depresiones).map((d) => d ?? 0)))} en {Object.keys(encia.medido.depresiones).length} troneras</div>}
                        {encia.medido.piezas.some((p) => p.eminencia_mm != null) && <div id="protesis-eminencias">Eminencias: sobresalen {mm(Math.min(...encia.medido.piezas.map((p) => p.eminencia_mm ?? 0)))} a {mm(Math.max(...encia.medido.piezas.map((p) => p.eminencia_mm ?? 0)))} por vestibular</div>}
                        <div>Separación al reborde: {encia.medido.separacion ? `${mm(encia.medido.separacion.min_mm)} lo menos · mediana ${mm(encia.medido.separacion.mediana_mm)}` : '—'}</div>
                        <div>Apoya en el reborde: {encia.medido.apoya_mm2.toFixed(0)} mm²</div>
                        <div>Del diente al reborde, lo menos: {mm(Math.min(...encia.medido.piezas.map((p) => p.al_reborde_mm)))}</div>
                        <div>{encia.medido.troneras.length} troneras llenas · {encia.medido.pedazos === 1 ? 'una sola pieza' : `${encia.medido.pedazos} pedazos`} · {encia.volumen_mm3?.toFixed(0)} mm³ · {encia.estanca ? 'estanca' : 'NO estanca'}</div>
                        <div className="flex gap-3 pt-1">
                            <a id="protesis-stl-encia" href={archivoDelMotor(encia.stl.encia)} download className="text-acento font-bold">Encía</a>
                            <a href={archivoDelMotor(encia.stl.dientes)} download className="text-acento font-bold">Dientes</a>
                            <a href={archivoDelMotor(encia.stl.entera)} download className="text-acento font-bold">Entera (una pieza)</a>
                        </div>
                    </div>
                )}
                {!fija && base && (
                    <div id="protesis-medidas" className="p-3 rounded-xl bg-surface border border-line space-y-1 tabular-nums text-[12px]">
                        <div className="font-bold text-[13px]">Medido sobre la malla</div>
                        <div>Base, lo más fino: {mm(base.espesor.min_mm)} (mín. del material {mm(base.espesor.minimo_mm, 1)}) · mediana {mm(base.espesor.mediana_mm)}</div>
                        <div>Encía sobre el cuello: {mm(Math.min(...base.piezas.map((p) => p.encia_sobre_el_cuello_mm)))} a {mm(Math.max(...base.piezas.map((p) => p.encia_sobre_el_cuello_mm)))}</div>
                        <div>Del diente al reborde, lo menos: {mm(Math.min(...base.piezas.map((p) => p.al_reborde_mm)))}</div>
                        {base.piezas.some((p) => p.eminencia_mm != null) && <div id="protesis-base-eminencias">Eminencias: sobresalen {mm(Math.min(...base.piezas.map((p) => p.eminencia_mm ?? 0)))} a {mm(Math.max(...base.piezas.map((p) => p.eminencia_mm ?? 0)))} por vestibular</div>}
                        {Object.keys(base.depresiones ?? {}).length > 0 && <div id="protesis-base-depresiones">Depresiones: se hunden {mm(Math.min(...Object.values(base.depresiones).map((d) => d.hunde_mm ?? 0)))} a {mm(Math.max(...Object.values(base.depresiones).map((d) => d.hunde_mm ?? 0)))} en {Object.keys(base.depresiones).length} troneras; base debajo del fondo, lo menos {mm(Math.min(...Object.values(base.depresiones).map((d) => d.base_debajo_mm)))}</div>}
                        {base.papilas.length > 0 && <div id="protesis-base-papilas">Papilas: suben {mm(Math.min(...base.papilas.map((p) => p.sube_mm)))} a {mm(Math.max(...base.papilas.map((p) => p.sube_mm)))} sobre la línea de la encía, en {base.papilas.length} troneras</div>}
                        {base.alivios.map((z, i) => <div key={i} className="protesis-alivio-medido">Zona de alivio {i + 1} ({z.area_mm2.toFixed(0)} mm²): {z.separacion_mm ? `separada ${mm(z.separacion_mm.min)} a ${mm(z.separacion_mm.mediana)} (pedido ${mm(z.separacion_mm.pedido)})` : 'sin medir'}</div>)}
                        {base.post_dam && <div id="protesis-postdam-medido">Post-dam: {mm(base.post_dam.largo_mm, 1)} de largo, entra en el paladar {mm(base.post_dam.entra_mm.min)} a {mm(base.post_dam.entra_mm.max)}</div>}
                        <div>Volumen de la base: {base.volumen_mm3?.toFixed(0)} mm³ · {base.estanca ? 'estanca' : 'NO estanca'}</div>
                        <div className="flex gap-3 pt-1">
                            <a id="protesis-stl-base" href={archivoDelMotor(base.stl.base)} download className="text-acento font-bold">Base</a>
                            <a href={archivoDelMotor(base.stl.dientes)} download className="text-acento font-bold">Dientes</a>
                            <a href={archivoDelMotor(base.stl.entera)} download className="text-acento font-bold">Entera</a>
                        </div>
                    </div>
                )}
            </div>

            {guia && <GuiaTrabajo titulo="Prótesis total" lecciones={LECCIONES_PROTESIS} progreso={progreso} sugerido={pasoProtesis(progreso)}
                                  onCerrar={() => setGuia(false)} />}

            <div className="flex-1 relative">
                {arcada ? (
                    <LienzoCAD url={archivoDelMotor(arcada.malla.archivo)} antagonista={montaje ? archivoDelMotor(montaje.archivo) : null}
                               pieza={hecha?.archivo ? archivoDelMotor(hecha.archivo) : null} margen={fija ? null : curva}
                               materiales={{ antagonista: 'esmalte', pieza: 'encia' }}
                               anclajes={marcando ? borde : marcandoCresta ? cresta : marcandoPd ? postDam : marcandoZona ? zona : marcandoJuego ? clicsJuego : null}
                               onClic={marcando ? (p) => setBorde((b) => [...b, p]) : marcandoCresta ? (p) => setCresta((c) => [...c, p])
                                   : marcandoPd ? (p) => setPostDam((c) => [...c, p]) : marcandoZona ? (p) => setZona((c) => [...c, p])
                                   : marcandoJuego ? (p) => setClicsJuego((c) => (c.length < CLICS_JUEGO.length ? [...c, p] : c)) : null} clicSoloEscaneo />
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
