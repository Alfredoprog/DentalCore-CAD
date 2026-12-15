/**
 * LA BARRA SOBRE IMPLANTES (`?pantalla=barra`): del escaneo con los implantes a la barra estanca, en tres pasos.
 *
 * 1. El escaneo de la encía con los implantes, del caso (`catalogar` + `abrir_malla`).
 * 2. Los implantes, clic a clic EN ORDEN de la arcada sobre la plataforma de cada uno. El eje de cada implante lo mide el
 *    Motor sobre la superficie alrededor del clic (la cara de la plataforma); la barra entra por el eje común.
 * 3. Las cotas, todas tipeadas y con su fuente: la sección y el área del conector son del fabricante de la barra o del
 *    material, la separación a la encía de la literatura o del protocolo. Sin valores por defecto (el Motor se niega
 *    sin fuente). La pantalla muestra lo que el Motor MIDIÓ sobre la malla y sus avisos tal cual.
 */
import { useMemo, useState } from 'react';
import { VolverAlDiseno } from '../navegacion/pantallas';
import { archivoDelMotor, pedir, subirAlMotor, type BarraDisenada, type Catalogo, type MallaAbierta, type PiezaCaso } from '../../motor';
import { CasoCAD } from '../diseno/CasoCAD';
import { LienzoCAD } from '../diseno/LienzoCAD';
import { BotonGuia, GuiaTrabajo, useGuiaAbierta } from '../tour/GuiaTrabajo';
import { LECCIONES_BARRA, pasoBarra, type ProgresoBarra } from '../tour/leccionesBarra';

const COTAS: { k: string; etiqueta: string; ayuda: string; unidad: string }[] = [
    { k: 'alto_mm', etiqueta: 'Alto de la sección', ayuda: 'del perfil de la barra (catálogo del fabricante)', unidad: 'mm' },
    { k: 'ancho_mm', etiqueta: 'Ancho de la sección', ayuda: 'del perfil de la barra (catálogo del fabricante)', unidad: 'mm' },
    { k: 'radio_esquina_mm', etiqueta: 'Radio de las esquinas', ayuda: '0 = rectangular; hasta la mitad del lado más corto', unidad: 'mm' },
    { k: 'separacion_encia_mm', etiqueta: 'Separación a la encía', ayuda: 'de la cara de abajo del segmento a la encía escaneada (para la higiene)', unidad: 'mm' },
    { k: 'area_conector_mm2', etiqueta: 'Área mínima del conector', ayuda: 'por debajo de esto no aprueba (del material)', unidad: 'mm²' },
    { k: 'diametro_pilar_mm', etiqueta: 'Diámetro del pilar', ayuda: 'el cilindro que asienta sobre cada implante', unidad: 'mm' },
];

const archivo = (p: PiezaCaso) => p.ruta.split('/').pop() ?? p.ruta;
const mm = (x: number | null | undefined, d = 2, u = 'mm') => (x == null ? '—' : `${x.toFixed(d).replace('.', ',')} ${u}`);

interface ModeloAnalogos {
    aprueba: boolean; avisos: string[]; stl: string; archivo: string;
    info: {
        analogos?: { diametro_mm: number | null; profundidad_mm: number | null; pared_min_mm: number | null; canal_hasta_la_base: boolean | null }[];
        mascara?: { volumen_mm3: number; piezas: number; alto_mm: number; stl?: string; archivo?: string } | null;
    };
}

interface PilarEnPreforma {
    aprueba: boolean; avisos: string[]; giro_grados: number; sobra_min_mm: number; peor_altura_mm: number;
    alto_preforma_mm: number; alto_pilar_mm: number; preforma: string;
}
interface PilarMedido {
    aprueba: boolean; avisos: string[]; stl: string; archivo: string; arcada: string; margen: [number, number, number][];
    medidas: {
        angulo_emergencia_max_grados: number; angulo_emergencia_mediana_grados: number; pared_minima_medida_mm: number;
        angulo_tangente_max_grados: number; perfil: string; curvatura_emergencia_mm: number;
        margen_sobre_plataforma_mm: { min: number; max: number }; altura_encia_mm: { min: number; max: number };
        alto_total_mm: number; volumen_mm3: number; cerrada: boolean; piezas: number;
        umbral_angulo: { grados: number; fuente: string };
    };
}

export function PantallaBarra() {
    const [carpeta, setCarpeta] = useState(() => localStorage.getItem('cad.carpeta') ?? '');
    const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
    const [errorCaso, setErrorCaso] = useState<string | null>(null);
    const [leyendo, setLeyendo] = useState(false);
    const [subiendo, setSubiendo] = useState<string | null>(null);
    const [casoSubido, setCasoSubido] = useState<string | null>(null);
    const [encia, setEncia] = useState<{ pieza: PiezaCaso; malla: MallaAbierta } | null>(null);
    // cada implante: el punto de la plataforma y, si salió del scanbody alineado, su eje (sin eje lo mide el Motor)
    const [implantes, setImplantes] = useState<{ punto: number[]; eje?: number[] }[]>([]);
    const puntosImpl = useMemo(() => implantes.map((i) => i.punto), [implantes]);
    // el scanbody del laboratorio (el CAD no trae ninguno: los fabricantes no dejan redistribuirlos): su STL en el caso,
    // dónde está la plataforma en su marco y la tolerancia de coincidencia, todo con fuente
    const [sb, setSb] = useState({ ruta: '', plataforma: '', eje: '', fuente: '', tol: '', fuenteTol: '', recorte: '' });
    const [sbMalla, setSbMalla] = useState<{ ruta: string; malla: string } | null>(null);
    const sbListo = !!sb.ruta && [sb.plataforma, sb.eje, sb.fuente, sb.tol, sb.fuenteTol].every((x) => x.trim() !== '');
    const tres = (x: string) => x.replace(/,(?=\d)/g, '.').split(/[\s;]+/).filter(Boolean).map(Number);
    const marcar = async (p: number[]) => {
        olvidar();
        if (!sb.ruta) { setImplantes((b) => [...b, { punto: p }]); return; }
        if (!sbListo || !encia) { setAviso(['Para alinear el scanbody faltan la plataforma, el eje, la tolerancia o sus fuentes.']); return; }
        setOcupado('Alineando el scanbody…');
        let malla = sbMalla?.ruta === sb.ruta ? sbMalla.malla : null;
        if (!malla) {
            const r = await pedir<MallaAbierta>('abrir_malla', { ruta: sb.ruta });
            if (!r.ok) { setOcupado(null); setAviso([r.error]); return; }
            malla = r.resultado.malla; setSbMalla({ ruta: sb.ruta, malla });
        }
        const r = await pedir<{ aprueba: boolean; avisos: string[]; plataforma?: number[]; eje?: number[]; coincidencia?: { p95_mm: number } }>('scanbody', {
            malla: encia.malla.malla, scanbody: malla, punto: p,
            plataforma: { punto: tres(sb.plataforma), eje: tres(sb.eje), fuente: sb.fuente },
            tolerancia_mm: Number(sb.tol.replace(',', '.')), fuente_tolerancia: sb.fuenteTol,
            recorte_mm: Number(sb.recorte.replace(',', '.') || '0'),
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.aprueba && r.resultado.plataforma && r.resultado.eje)
            setImplantes((b) => [...b, { punto: r.resultado.plataforma!, eje: r.resultado.eje! }]);
    };
    const [marcando, setMarcando] = useState(false);
    const [cotas, setCotas] = useState<Record<string, string>>({});
    const [fuente, setFuente] = useState('');
    const [ocupado, setOcupado] = useState<string | null>(null);
    const [aviso, setAviso] = useState<string[]>([]);
    const [barra, setBarra] = useState<BarraDisenada | null>(null);
    // la forma de la sección (las medidas siguen siendo las de arriba) y la estructura secundaria, opcional
    const [perfil, setPerfil] = useState<'rectangular' | 'redondo' | 'ovalado' | 'hader' | 'puntos'>('rectangular');
    // la sección exacta del catálogo: una línea por punto, «lateral vertical» en mm
    const [puntosTxt, setPuntosTxt] = useState('');
    const puntos = useMemo(() => puntosTxt.split('\n').map((l) => l.trim()).filter(Boolean)
        .map((l) => l.replace(/,(?=\d)/g, '.').split(/[\s;]+/).map(Number)), [puntosTxt]);
    const [alma, setAlma] = useState('');
    const [conSecundaria, setConSecundaria] = useState(false);
    const [sec, setSec] = useState({ holgura: '', espesor: '', fuente: '' });
    // la reducción desde el encerado (opcional): qué archivo del caso es el encerado y el espacio que dejan los dientes
    const [enc, setEnc] = useState({ ruta: '', espacio: '', fuente: '', forma: 'plano' as 'plano' | 'anatomica' });

    // EL MODELO CON ANÁLOGOS: sobre los implantes alineados con el scanbody, el alojamiento del análogo del fabricante
    // (y, si se pide, la máscara de encía aparte). Todas las medidas con su fuente; sin valores por defecto
    const [an, setAn] = useState({ diametro: '', profundidad: '', holgura: '', canal: '', fuente: '', total: '', base: '', fuenteBase: '',
                                   mascara: false, mRadio: '', mProf: '', mHolgura: '', mFuente: '' });
    const [modeloAn, setModeloAn] = useState<ModeloAnalogos | null>(null);
    const conEje = implantes.filter((i) => i.eje).length;
    const num = (x: string) => Number(x.replace(',', '.'));
    const anListo = [an.diametro, an.profundidad, an.holgura, an.fuente, an.total, an.base, an.fuenteBase].every((x) => x.trim() !== '')
        && (!an.mascara || [an.mRadio, an.mProf, an.mHolgura, an.mFuente].every((x) => x.trim() !== ''));
    const modeloConAnalogos = async () => {
        if (!encia) return;
        setOcupado('Armando el modelo con análogos…'); setModeloAn(null);
        const r = await pedir<ModeloAnalogos>('modelo', {
            malla: encia.malla.malla, altura_total_mm: num(an.total), altura_minima_base_mm: num(an.base), fuente: an.fuenteBase,
            implantes: implantes.map((i) => i.punto),
            analogo: { diametro_mm: num(an.diametro), profundidad_mm: num(an.profundidad), holgura_mm: num(an.holgura),
                       canal_tornillo_mm: an.canal.trim() ? num(an.canal) : 0, fuente: an.fuente },
            ...(an.mascara ? { mascara: { radio_mm: num(an.mRadio), profundidad_mm: num(an.mProf), holgura_mm: num(an.mHolgura), fuente: an.mFuente } } : {}),
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos); setModeloAn(r.resultado);
    };

    // EL PILAR PERSONALIZADO: sobre un implante alineado con el scanbody, la pieza a medida entre la ti-base y la corona.
    // Las medidas de la ti-base son del fabricante y la forma del pilar, del protocolo: todas con su fuente
    const [pl, setPl] = useState({ implante: 0, diametro: '', alto: '', holgura: '', canal: '', fuenteTb: '',
                                   md: '', vl: '', subg: '', hombro: '', munon: '', conv: '', pared: '', curv: '', fuente: '' });
    const [pilar, setPilar] = useState<PilarMedido | null>(null);
    const conScanbody = implantes.map((i, k) => ({ i, k })).filter(({ i }) => i.eje);
    // la curvatura de la emergencia es opcional: vacía, recta
    const plListo = Object.entries(pl).every(([k, v]) => k === 'implante' || k === 'curv' || String(v).trim() !== '');
    const armarPilar = async () => {
        if (!encia) return;
        const imp = conScanbody.find(({ k }) => k === pl.implante) ?? conScanbody[0];
        if (!imp) return;
        setOcupado('Armando el pilar…'); setPilar(null);
        const r = await pedir<PilarMedido>('pilar', {
            malla: encia.malla.malla, implante: imp.i.punto,
            tibase: { diametro_mm: num(pl.diametro), alto_mm: num(pl.alto), holgura_mm: num(pl.holgura), canal_tornillo_mm: num(pl.canal), fuente: pl.fuenteTb },
            pilar: { ancho_md_mm: num(pl.md), ancho_vl_mm: num(pl.vl), subgingival_mm: num(pl.subg), hombro_mm: num(pl.hombro),
                     alto_munon_mm: num(pl.munon), convergencia_grados: num(pl.conv), pared_minima_mm: num(pl.pared),
                     curvatura_emergencia_mm: pl.curv.trim() ? num(pl.curv) : 0, fuente: pl.fuente },
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.stl) setPilar(r.resultado);
    };

    // LA PREFORMA: el STL del bloque del fabricante (la conexión ya mecanizada); el Motor busca el giro en que el pilar
    // entra con el margen de fresado declarado
    const [pf, setPf] = useState({ margen: '', fuente: '' });
    const [preforma, setPreforma] = useState<{ nombre: string; ruta: string } | null>(null);
    const [enPreforma, setEnPreforma] = useState<PilarEnPreforma | null>(null);
    const subirPreforma = async (f: File) => {
        const caso = casoSubido ?? `caso_${Date.now().toString(36)}`;
        setCasoSubido(caso);
        const r = await subirAlMotor(caso, f);
        if (!r.ok) { setAviso([`${f.name}: ${r.error}`]); return; }
        setPreforma({ nombre: f.name, ruta: `${r.resultado.carpeta}/${f.name}` }); setEnPreforma(null);
    };
    const verificarPreforma = async () => {
        if (!encia || !preforma) return;
        setOcupado('Buscando el giro en que el pilar entra en la preforma…'); setEnPreforma(null);
        const r = await pedir<PilarEnPreforma>('pilar_en_preforma', { malla: encia.malla.malla, preforma: preforma.ruta,
            cotas: { margen_mm: num(pf.margen), fuente: pf.fuente } });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.giro_grados !== undefined) setEnPreforma(r.resultado);
    };

    const olvidar = () => { setBarra(null); setAviso([]); setModeloAn(null); setPilar(null); setEnPreforma(null); };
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
        setOcupado('Abriendo el escaneo…');
        const r = await pedir<MallaAbierta>('abrir_malla', { ruta: p.ruta });
        setOcupado(null);
        if (!r.ok) { setErrorCaso(r.error); return; }
        setEncia({ pieza: p, malla: r.resultado }); setImplantes([]); setMarcando(true); olvidar();
    };
    const disenar = async () => {
        if (!encia) return;
        const c: Record<string, unknown> = { fuente, perfil, alma_mm: perfil === 'hader' ? Number(alma.replace(',', '.') || 'NaN') : 0,
            ...(perfil === 'puntos' ? { puntos } : {}) };
        for (const { k } of COTAS) c[k] = Number((cotas[k] ?? '').replace(',', '.') || (k === 'radio_esquina_mm' ? '0' : 'NaN'));
        // la redonda tiene un solo diámetro: el ancho
        if (perfil === 'redondo') c.alto_mm = c.ancho_mm;
        setOcupado('Diseñando la barra (unos segundos)…'); setBarra(null);
        let encerado: Record<string, unknown> | undefined;
        if (enc.ruta) {
            const re = await pedir<MallaAbierta>('abrir_malla', { ruta: enc.ruta });
            if (!re.ok) { setOcupado(null); setAviso([re.error]); return; }
            encerado = { malla: re.resultado.malla, espacio_mm: Number(enc.espacio.replace(',', '.')), fuente: enc.fuente, forma: enc.forma };
        }
        const r = await pedir<BarraDisenada>('barra', {
            ...(encerado ? { encerado } : {}),
            malla: encia.malla.malla, implantes, cotas: c,
            ...(conSecundaria ? { secundaria: { holgura_mm: Number(sec.holgura.replace(',', '.')), espesor_mm: Number(sec.espesor.replace(',', '.')), fuente: sec.fuente } } : {}),
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setBarra(r.resultado); setAviso(r.resultado.avisos);
    };

    const cotasListas = useMemo(() => COTAS.every(({ k }) => k === 'radio_esquina_mm' || (perfil === 'redondo' && k === 'alto_mm')
        || ((cotas[k] ?? '').trim() !== '' && Number.isFinite(Number(cotas[k].replace(',', '.'))))) && fuente.trim() !== ''
        && (perfil !== 'hader' || alma.trim() !== '')
        && (perfil !== 'puntos' || (puntos.length >= 3 && puntos.every((q) => q.length === 2 && q.every(Number.isFinite))))
        && (!conSecundaria || (sec.holgura.trim() !== '' && sec.espesor.trim() !== '' && sec.fuente.trim() !== ''))
        && (!enc.ruta || (enc.espacio.trim() !== '' && enc.fuente.trim() !== '')), [cotas, fuente, perfil, alma, conSecundaria, sec, enc, puntos]);
    const [guia, setGuia] = useGuiaAbierta('barra');
    const progresoGuia: ProgresoBarra = {
        archivos: !!catalogo && catalogo.identificadas.length + catalogo.sin_identificar.length > 0, escaneo: !!encia,
        implantes: implantes.length, cotasListas, disenada: !!barra, aprueba: !!barra?.aprueba, modeloAnalogos: !!modeloAn, pilar: !!pilar,
    };

    return (
        <div className="h-screen flex bg-app text-ink text-[13px]">
            <div className="w-[360px] shrink-0 p-4 space-y-3 overflow-auto border-r border-line">
                <VolverAlDiseno actual="barra" />
                <div className="flex items-center gap-2">
                    <div className="flex-1 font-extrabold text-[16px]">Barra sobre implantes</div>
                    <BotonGuia abierta={guia} onClick={() => setGuia(!guia)} />
                </div>
                {!encia && <div className="text-muted">Elegí el escaneo de la encía con los implantes (o sus scanbodies).</div>}

                {encia && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">1 · Escaneo</div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted truncate flex-1" title={encia.pieza.ruta}>{archivo(encia.pieza)}</span>
                            <button onClick={() => { setEncia(null); setImplantes([]); olvidar(); }} className="h-7 px-2 rounded-md border border-line">Cambiar</button>
                        </div>
                    </div>
                )}

                {encia && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">2 · Implantes</div>
                        <div className="flex gap-1.5 items-center">
                            <span id="barra-implantes" className="text-muted">{implantes.length ? `${implantes.length} marcados` : 'sin marcar'}</span>
                            <button id="barra-marcar" onClick={() => { setMarcando(!marcando); olvidar(); }}
                                    className={`ml-auto h-7 px-2 rounded-md border ${marcando ? 'border-acento text-acento font-bold' : 'border-line'}`}>
                                {marcando ? 'Listo' : 'Marcar'}
                            </button>
                            {implantes.length > 0 && (
                                <button onClick={() => { setImplantes((b) => b.slice(0, -1)); olvidar(); }} className="h-7 px-2 rounded-md border border-line">Deshacer</button>
                            )}
                        </div>
                        {marcando && <div className="text-muted">{sb.ruta
                            ? 'Clic en la punta de cada scanbody, en orden de la arcada: el Motor alinea el STL y toma la plataforma y el eje de ahí.'
                            : 'Clic en el centro de la plataforma de cada implante, en orden de la arcada (de un extremo al otro).'}</div>}
                        <div className="text-muted text-[11px] pt-1">Con scanbody (opcional): el STL que bajó el laboratorio del fabricante</div>
                        <select id="barra-sb" value={sb.ruta} onChange={(e) => { setSb((x) => ({ ...x, ruta: e.target.value })); setImplantes([]); olvidar(); }}
                                className="w-full h-7 rounded-md bg-app border border-line px-1">
                            <option value="">sin scanbody (clic en la plataforma)</option>
                            {[...(catalogo?.identificadas ?? []), ...(catalogo?.sin_identificar ?? [])].filter((p) => p.ruta !== encia?.pieza.ruta).map((p) => (
                                <option key={p.ruta} value={p.ruta}>{p.ruta.split('/').pop()}</option>
                            ))}
                        </select>
                        {sb.ruta && (
                            <div className="grid grid-cols-2 gap-1">
                                {([['plataforma', 'Plataforma en el STL (x y z)'], ['eje', 'Eje hacia la prótesis (x y z)'], ['fuente', 'Fuente de la plataforma'],
                                   ['tol', 'Tolerancia (mm)'], ['fuenteTol', 'Fuente de la tolerancia'], ['recorte', 'Recorte abajo (mm)']] as const).map(([k, ph]) => (
                                    <input key={k} id={`barra-sb-${k}`} value={sb[k]} placeholder={ph} title={ph}
                                           onChange={(e) => { setSb((x) => ({ ...x, [k]: e.target.value })); olvidar(); }}
                                           className="h-7 rounded-md bg-app border border-line px-1.5 text-[11px]" />
                                ))}
                            </div>
                        )}
                    </div>
                )}

                {encia && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">3 · Cotas</div>
                        <div className="text-muted">Sin valores por defecto: salen del perfil de la barra y del material.</div>
                        <div className="flex gap-1 flex-wrap" title="La forma de la sección. Las medidas son las del catálogo del fabricante">
                            {(['rectangular', 'redondo', 'ovalado', 'hader', 'puntos'] as const).map((f) => (
                                <button key={f} id={`barra-perfil-${f}`} onClick={() => { setPerfil(f); olvidar(); }}
                                        className={`h-7 px-2 rounded-md border ${perfil === f ? 'border-acento text-acento font-bold' : 'border-line'}`}>
                                    {{ rectangular: 'Rectangular', redondo: 'Redonda', ovalado: 'Ovalada', hader: 'Hader', puntos: 'Del catálogo' }[f]}
                                </button>
                            ))}
                        </div>
                        {perfil === 'puntos' && (
                            <div className="space-y-1" title="La sección exacta del fabricante: el contorno en orden, un punto por línea, «lateral vertical» en mm. Ancho y alto de abajo tienen que coincidir con la caja de los puntos">
                                <textarea id="barra-puntos" value={puntosTxt} rows={5} placeholder={'-1 0\n1 0\n1 4\n-1 4'}
                                          onChange={(e) => { setPuntosTxt(e.target.value); olvidar(); }}
                                          className="w-full rounded-md bg-app border border-line px-1.5 py-1 tabular-nums font-mono text-[12px]" />
                                <div className="text-muted text-[11px]">{puntos.length} puntos · el contorno de la sección copiado del catálogo, con su fuente abajo</div>
                            </div>
                        )}
                        {perfil === 'hader' && (
                            <div className="flex gap-1.5 items-center" title="El ancho del alma, de la cabeza a la base (la cabeza es el ancho de la sección)">
                                <span className="text-muted flex-1">Ancho del alma</span>
                                <input id="barra-alma_mm" value={alma} placeholder="mm" onChange={(e) => { setAlma(e.target.value); olvidar(); }}
                                       className="w-20 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                <span className="text-muted w-7">mm</span>
                            </div>
                        )}
                        {COTAS.filter(({ k }) => !(k === 'radio_esquina_mm' && perfil !== 'rectangular') && !(k === 'alto_mm' && perfil === 'redondo')).map(({ k, etiqueta, ayuda, unidad }) => (
                            <div key={k} className="flex gap-1.5 items-center" title={ayuda}>
                                <span className="text-muted flex-1">{etiqueta}</span>
                                <input id={`barra-${k}`} value={cotas[k] ?? ''} placeholder={k === 'radio_esquina_mm' ? '0' : unidad}
                                       onChange={(e) => { setCotas((c) => ({ ...c, [k]: e.target.value })); olvidar(); }}
                                       className="w-20 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                <span className="text-muted w-7">{unidad}</span>
                            </div>
                        ))}
                        <input id="barra-fuente" value={fuente} placeholder="Fuente (catálogo de la barra, IFU, literatura…)"
                               onChange={(e) => { setFuente(e.target.value); olvidar(); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        <label className="flex gap-2 items-center cursor-pointer" title="La estructura que calza encima de la barra (la del sobredentado), sin retenciones: sale por el eje común">
                            <input id="barra-secundaria" type="checkbox" checked={conSecundaria} onChange={(e) => { setConSecundaria(e.target.checked); olvidar(); }} />
                            <span>Estructura secundaria</span>
                        </label>
                        {conSecundaria && (
                            <div className="flex gap-1.5 items-center">
                                <input id="barra-sec-holgura" value={sec.holgura} placeholder="holgura" onChange={(e) => { setSec((x) => ({ ...x, holgura: e.target.value })); olvidar(); }}
                                       className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                <input id="barra-sec-espesor" value={sec.espesor} placeholder="espesor" onChange={(e) => { setSec((x) => ({ ...x, espesor: e.target.value })); olvidar(); }}
                                       className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                <input id="barra-sec-fuente" value={sec.fuente} placeholder="fuente" onChange={(e) => { setSec((x) => ({ ...x, fuente: e.target.value })); olvidar(); }}
                                       className="flex-1 min-w-0 h-7 rounded-md bg-app border border-line px-1.5" />
                            </div>
                        )}
                        <div className="text-muted pt-1" title="Donde el encerado pasa por encima, el techo de la barra se recorta a lo más alto del encerado menos este espacio (lo que ocupan los dientes y su base)">Reducir desde el encerado (opcional)</div>
                        <select id="barra-encerado" value={enc.ruta} onChange={(e) => { setEnc((x) => ({ ...x, ruta: e.target.value })); olvidar(); }}
                                className="w-full h-7 rounded-md bg-app border border-line px-1.5">
                            <option value="">sin encerado</option>
                            {[...(catalogo?.identificadas ?? []), ...(catalogo?.sin_identificar ?? [])].filter((p) => p.ruta !== encia?.pieza.ruta).map((p) => (
                                <option key={p.ruta} value={p.ruta}>{p.ruta.split('/').pop()}</option>
                            ))}
                        </select>
                        {enc.ruta && (
                            <div className="flex gap-1.5 items-center">
                                <input id="barra-enc-espacio" value={enc.espacio} placeholder="espacio" onChange={(e) => { setEnc((x) => ({ ...x, espacio: e.target.value })); olvidar(); }}
                                       className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                <select id="barra-enc-forma" value={enc.forma} onChange={(e) => { setEnc((x) => ({ ...x, forma: e.target.value as 'plano' | 'anatomica' })); olvidar(); }}
                                        title="Plano: el techo de cada tramo por lo más bajo del encerado en el ancho. Anatómico: el techo sigue la superficie del encerado"
                                        className="h-7 rounded-md bg-app border border-line px-1">
                                    <option value="plano">plano</option>
                                    <option value="anatomica">anatómico</option>
                                </select>
                                <input id="barra-enc-fuente" value={enc.fuente} placeholder="fuente del espacio" onChange={(e) => { setEnc((x) => ({ ...x, fuente: e.target.value })); olvidar(); }}
                                       className="flex-1 min-w-0 h-7 rounded-md bg-app border border-line px-1.5" />
                            </div>
                        )}
                        <button id="barra-disenar" disabled={!!ocupado || implantes.length < 2 || !cotasListas} onClick={() => void disenar()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Diseñar</button>
                    </div>
                )}

                {encia && (
                    <div id="barra-modelo-analogos" className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">4 · Modelo con análogos</div>
                        <div className="text-muted">El modelo que se imprime con un agujero para el análogo en cada implante, donde estaba el scanbody.
                            {conEje === 0 ? ' Hace falta marcar los implantes con el scanbody (paso 2): de ahí salen la plataforma y el eje.' : ` ${conEje} implante(s) alineados.`}</div>
                        <div className="grid grid-cols-2 gap-1">
                            {([['diametro', 'Ø del análogo (mm)'], ['profundidad', 'Profundidad (mm)'], ['holgura', 'Holgura por lado (mm)'],
                               ['canal', 'Canal del tornillo Ø (mm, vacío = sin)'], ['total', 'Altura total del modelo (mm)'], ['base', 'Base mínima (mm)']] as const).map(([k, ph]) => (
                                <input key={k} id={`analogo-${k}`} value={an[k]} placeholder={ph} title={ph}
                                       onChange={(e) => { setAn((x) => ({ ...x, [k]: e.target.value })); setModeloAn(null); }}
                                       className="h-7 rounded-md bg-app border border-line px-1.5 text-[11px]" />
                            ))}
                        </div>
                        <input id="analogo-fuente" value={an.fuente} placeholder="Fuente del análogo (catálogo del fabricante)"
                               onChange={(e) => { setAn((x) => ({ ...x, fuente: e.target.value })); setModeloAn(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5 text-[11px]" />
                        <input id="analogo-fuente-base" value={an.fuenteBase} placeholder="Fuente de la base (impresora, resina)"
                               onChange={(e) => { setAn((x) => ({ ...x, fuenteBase: e.target.value })); setModeloAn(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5 text-[11px]" />
                        <label className="flex gap-1.5 items-center" title="La encía alrededor del implante sale como pieza aparte, para imprimir en material blando">
                            <input id="analogo-mascara" type="checkbox" checked={an.mascara} onChange={(e) => { setAn((x) => ({ ...x, mascara: e.target.checked })); setModeloAn(null); }} />
                            Máscara de encía
                        </label>
                        {an.mascara && (
                            <div className="grid grid-cols-2 gap-1">
                                {([['mRadio', 'Radio (mm)'], ['mProf', 'Bajo la plataforma (mm)'], ['mHolgura', 'Holgura (mm)'], ['mFuente', 'Fuente (material blando)']] as const).map(([k, ph]) => (
                                    <input key={k} id={`analogo-${k}`} value={an[k]} placeholder={ph} title={ph}
                                           onChange={(e) => { setAn((x) => ({ ...x, [k]: e.target.value })); setModeloAn(null); }}
                                           className="h-7 rounded-md bg-app border border-line px-1.5 text-[11px]" />
                                ))}
                            </div>
                        )}
                        <button id="analogo-armar" disabled={!!ocupado || conEje === 0 || !anListo} onClick={() => void modeloConAnalogos()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Armar el modelo</button>
                        {modeloAn && (
                            <div id="analogo-medidas" className="pt-1 space-y-0.5 tabular-nums">
                                <div className="font-semibold">{modeloAn.aprueba ? 'El modelo aprueba' : 'El modelo NO aprueba'}</div>
                                {(modeloAn.info.analogos ?? []).map((m, k) => (
                                    <div key={k}>Análogo {k + 1}: Ø {mm(m.diametro_mm, 2)}, {mm(m.profundidad_mm, 2)} de hondo · pared más fina {mm(m.pared_min_mm, 2)}
                                        {m.canal_hasta_la_base === true ? ' · canal hasta la base' : ''}</div>
                                ))}
                                {modeloAn.info.mascara && <div>Máscara: {modeloAn.info.mascara.volumen_mm3.toFixed(0)} mm³ en {modeloAn.info.mascara.piezas} pieza(s), {mm(modeloAn.info.mascara.alto_mm, 1)} de alto</div>}
                                <div className="text-muted text-[11px]">Análogo: {an.fuente}. Medido por Motor/modelo_imprimible.py.</div>
                                <a id="analogo-stl" href={archivoDelMotor(modeloAn.stl)} download className="inline-block mt-1 text-acento font-bold">Descargar el modelo</a>
                                {modeloAn.info.mascara?.stl && <a id="analogo-mascara-stl" href={archivoDelMotor(modeloAn.info.mascara.stl)} download className="block text-acento font-bold">Descargar la máscara</a>}
                            </div>
                        )}
                    </div>
                )}

                {encia && (
                    <div id="barra-pilar" className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">5 · Pilar personalizado</div>
                        <div className="text-muted">La pieza a medida que va pegada a la base de titanio (ti-base) y sostiene la corona: sale de la encía con la forma que se le da, y arriba es un muñón.
                            {conScanbody.length === 0 ? ' Hace falta un implante marcado con el scanbody (paso 2).' : ''}</div>
                        {conScanbody.length > 1 && (
                            <select id="pilar-implante" value={pl.implante} onChange={(e) => { setPl((x) => ({ ...x, implante: Number(e.target.value) })); setPilar(null); }}
                                    className="w-full h-7 rounded-md bg-app border border-line px-1.5 text-[11px]">
                                {conScanbody.map(({ k }) => <option key={k} value={k}>Implante {k + 1}</option>)}
                            </select>
                        )}
                        <div className="text-[11px] font-semibold">Ti-base (del fabricante)</div>
                        <div className="grid grid-cols-2 gap-1">
                            {([['diametro', 'Ø (mm)'], ['alto', 'Alto (mm)'], ['holgura', 'Cemento por lado (mm)'], ['canal', 'Canal del tornillo Ø (mm)']] as const).map(([k, ph]) => (
                                <input key={k} id={`pilar-${k}`} value={pl[k]} placeholder={ph} title={ph}
                                       onChange={(e) => { setPl((x) => ({ ...x, [k]: e.target.value })); setPilar(null); }}
                                       className="h-7 rounded-md bg-app border border-line px-1.5 text-[11px]" />
                            ))}
                        </div>
                        <input id="pilar-fuente-tb" value={pl.fuenteTb} placeholder="Fuente de la ti-base (catálogo del fabricante)"
                               onChange={(e) => { setPl((x) => ({ ...x, fuenteTb: e.target.value })); setPilar(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5 text-[11px]" />
                        <div className="text-[11px] font-semibold">Forma del pilar</div>
                        <div className="grid grid-cols-2 gap-1">
                            {([['md', 'Ancho MD en el margen (mm)'], ['vl', 'Ancho VL en el margen (mm)'], ['subg', 'Margen bajo la encía (mm)'], ['hombro', 'Hombro (mm)'],
                               ['munon', 'Alto del muñón (mm)'], ['conv', 'Convergencia (°)'], ['pared', 'Pared mínima (mm)'],
                               ['curv', 'Curvatura de la emergencia (mm; − cóncava, + convexa; vacía, recta)']] as const).map(([k, ph]) => (
                                <input key={k} id={`pilar-${k}`} value={pl[k]} placeholder={ph} title={ph}
                                       onChange={(e) => { setPl((x) => ({ ...x, [k]: e.target.value })); setPilar(null); }}
                                       className="h-7 rounded-md bg-app border border-line px-1.5 text-[11px]" />
                            ))}
                        </div>
                        <input id="pilar-fuente" value={pl.fuente} placeholder="Fuente de la forma (protocolo, fabricante del material)"
                               onChange={(e) => { setPl((x) => ({ ...x, fuente: e.target.value })); setPilar(null); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5 text-[11px]" />
                        <button id="pilar-armar" disabled={!!ocupado || conScanbody.length === 0 || !plListo} onClick={() => void armarPilar()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">Armar el pilar</button>
                        {pilar && (
                            <div id="pilar-medidas" className="pt-1 space-y-0.5 tabular-nums">
                                <div className="font-semibold">{pilar.aprueba ? 'El pilar aprueba' : 'El pilar NO aprueba'}</div>
                                <div>Encía alrededor: {mm(pilar.medidas.altura_encia_mm.min, 1)} a {mm(pilar.medidas.altura_encia_mm.max, 1)} sobre la plataforma · margen a {mm(pilar.medidas.margen_sobre_plataforma_mm.min, 1)}–{mm(pilar.medidas.margen_sobre_plataforma_mm.max, 1)}</div>
                                <div className={pilar.medidas.angulo_emergencia_max_grados > pilar.medidas.umbral_angulo.grados ? 'text-riesgo' : ''}>
                                    Ángulo de emergencia: hasta {pilar.medidas.angulo_emergencia_max_grados.toFixed(0)}° (mediana {pilar.medidas.angulo_emergencia_mediana_grados.toFixed(0)}°; aviso por encima de {pilar.medidas.umbral_angulo.grados}°)</div>
                                <div>Perfil {pilar.medidas.perfil}{pilar.medidas.curvatura_emergencia_mm ? ` (${mm(pilar.medidas.curvatura_emergencia_mm)} a media altura)` : ''} · tangente más empinada {pilar.medidas.angulo_tangente_max_grados.toFixed(0)}°</div>
                                <div>Pared más fina alrededor de la ti-base: {mm(pilar.medidas.pared_minima_medida_mm)} · alto total {mm(pilar.medidas.alto_total_mm, 1)}</div>
                                <div>{pilar.medidas.volumen_mm3.toFixed(0)} mm³ · {pilar.medidas.cerrada && pilar.medidas.piezas === 1 ? 'cerrado, una pieza' : 'NO cerrado'}</div>
                                <div className="text-muted text-[11px]">Umbral del ángulo: {pilar.medidas.umbral_angulo.fuente}. Medido por Motor/pilar_personalizado.py.</div>
                                <a id="pilar-stl" href={archivoDelMotor(pilar.stl)} download className="block text-acento font-bold">Descargar el pilar</a>
                                <a id="pilar-arcada" href={archivoDelMotor(pilar.arcada)} download className="block text-acento font-bold">Descargar la arcada con el pilar (para la corona)</a>
                                <div className="text-muted text-[11px]">La corona de encima se diseña en «Corona»: se abre esa arcada y el margen se marca sobre el pilar.</div>
                                <div className="pt-2 space-y-1">
                                    <div className="font-semibold">¿Sale de una preforma?</div>
                                    <div className="text-muted text-[11px]">El bloque de titanio con la conexión ya hecha: su STL del fabricante (conexión sobre z, plataforma en z = 0).</div>
                                    <label className="flex h-7 rounded-md border border-line items-center justify-center cursor-pointer">
                                        {preforma ? preforma.nombre : 'Elegir el STL de la preforma…'}
                                        <input id="preforma-archivo" type="file" accept=".stl" className="hidden"
                                               onChange={(e) => { const f = e.target.files?.[0]; if (f) void subirPreforma(f); e.target.value = ''; }} />
                                    </label>
                                    <div className="flex gap-1.5 items-center" title="Lo que la fresa necesita entre el pilar y la superficie del bloque">
                                        <span className="text-muted flex-1">Margen de fresado</span>
                                        <input id="preforma-margen" value={pf.margen} placeholder="mm" onChange={(e) => setPf((x) => ({ ...x, margen: e.target.value }))}
                                               className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                    </div>
                                    <input id="preforma-fuente" value={pf.fuente} placeholder="Fuente (fabricante de la fresadora o de la preforma)"
                                           onChange={(e) => setPf((x) => ({ ...x, fuente: e.target.value }))} className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                                    <button id="preforma-verificar" disabled={!!ocupado || !preforma || !pf.margen.trim() || !pf.fuente.trim()} onClick={() => void verificarPreforma()}
                                            className="w-full h-7 rounded-md bg-acento text-white font-bold disabled:opacity-50">Verificar en la preforma</button>
                                    {enPreforma && (
                                        <div id="preforma-medido" className={enPreforma.aprueba ? '' : 'text-riesgo'}>
                                            {enPreforma.aprueba ? 'Entra' : 'NO entra'} girado {enPreforma.giro_grados.toFixed(1).replace('.', ',')}°: le sobran {mm(enPreforma.sobra_min_mm)} en el peor punto
                                            (a {mm(enPreforma.peor_altura_mm, 1)} de la plataforma) · pilar {mm(enPreforma.alto_pilar_mm, 1)} de alto, preforma {mm(enPreforma.alto_preforma_mm, 1)}
                                        </div>
                                    )}
                                </div>
                            </div>
                        )}
                    </div>
                )}

                {ocupado && <div className="text-muted">{ocupado}</div>}
                {(aviso.length > 0 || barra) && (
                    <div id="barra-avisos" className={`p-2 rounded-md border ${barra?.aprueba ? 'border-green-600' : 'border-amber-500'}`}>
                        {barra && <div className="font-semibold">{barra.aprueba ? 'La barra aprueba' : 'La barra NO aprueba'}</div>}
                        {aviso.map((a) => <div key={a} className="text-[12px] mt-1">· {a}</div>)}
                    </div>
                )}
                {barra?.seccion && (
                    <div id="barra-medidas" className="p-3 rounded-xl bg-surface border border-line space-y-1 tabular-nums">
                        <div className="font-bold">Medido sobre la malla</div>
                        <div>Sección, la más chica: {mm(barra.seccion.area_min_mm2, 2, 'mm²')} (pedida {mm(barra.seccion.requerida_mm2, 1, 'mm²')}, {barra.seccion.cortes} cortes; la del perfil {barra.perfil}: {mm(barra.area_analitica_mm2, 2, 'mm²')})</div>
                        <div>Separación a la encía, la menor: {mm(barra.separacion?.min_mm)} (pedida {mm(barra.separacion?.pedida_mm)})</div>
                        <div>Largo: {mm(barra.largo_mm, 1)} · implantes fuera del eje común: {barra.divergencia_grados?.map((d) => `${d.toFixed(1).replace('.', ',')}°`).join(', ')}</div>
                        <div>Volumen: {barra.volumen_mm3?.toFixed(0) ?? '—'} mm³ · {barra.estanca ? 'estanca' : 'NO estanca'}</div>
                        {barra.encerado && <div>Encerado ({barra.encerado.forma === 'anatomica' ? 'anatómico' : 'plano'}): encima en {mm(barra.encerado.cubierto_mm, 1)}, reducida en {mm(barra.encerado.reducido_mm, 1)} · espacio al encerado, el menor: {mm(barra.encerado.espacio_min_mm)} (pedido {mm(barra.encerado.espacio_pedido_mm)}; {barra.encerado.fuente}) · alto mínimo {mm(barra.encerado.alto_min_mm)}</div>}
                        <div className="text-muted text-[11px]">Cotas: {barra.fuente}. Medido por Motor/barra.py, a paso {mm(barra.paso_mm, 2)}.</div>
                        {barra.stl && <a id="barra-stl" href={archivoDelMotor(barra.stl)} download className="inline-block mt-1 text-acento font-bold">Descargar STL</a>}
                    </div>
                )}
                {barra?.secundaria && (
                    <div id="barra-secundaria-medidas" className="p-3 rounded-xl bg-surface border border-line space-y-1 tabular-nums">
                        <div className="font-bold">Estructura secundaria {barra.secundaria.aprueba ? '' : '(NO aprueba)'}</div>
                        <div>Holgura a la barra, la menor: {mm(barra.secundaria.holgura?.min_mm)} (pedida {mm(barra.secundaria.holgura?.pedida_mm)}; arriba {mm(barra.secundaria.holgura?.arriba_mediana_mm)})</div>
                        <div>Espesor arriba: {mm(barra.secundaria.espesor?.arriba_mediana_mm)} (pedido {mm(barra.secundaria.espesor?.pedido_mm)})</div>
                        <div>Puntos con barra encima: {barra.secundaria.puntos_con_barra_encima ?? '—'} · {barra.secundaria.estanca ? 'estanca' : 'NO estanca'}</div>
                        <div className="text-muted text-[11px]">Holgura y espesor: {barra.secundaria.fuente}.</div>
                        {barra.secundaria.stl && <a id="barra-sec-stl" href={archivoDelMotor(barra.secundaria.stl)} download className="inline-block mt-1 text-acento font-bold">Descargar STL de la secundaria</a>}
                    </div>
                )}
            </div>

            {guia && <GuiaTrabajo titulo="Barra" lecciones={LECCIONES_BARRA} progreso={progresoGuia} sugerido={pasoBarra(progresoGuia)}
                                  onCerrar={() => setGuia(false)} />}

            <div className="flex-1 relative">
                {encia ? (
                    // con el modelo de análogos armado se ve ése (con los agujeros) y la máscara de encía encima
                    <LienzoCAD url={archivoDelMotor(modeloAn?.archivo ?? encia.malla.archivo)}
                               pieza={pilar ? archivoDelMotor(pilar.archivo) : modeloAn ? (modeloAn.info.mascara?.archivo ? archivoDelMotor(modeloAn.info.mascara.archivo) : null)
                                   : barra?.archivo ? archivoDelMotor(barra.archivo) : null}
                               antagonista={barra?.secundaria?.archivo ? archivoDelMotor(barra.secundaria.archivo) : null}
                               margen={puntosImpl.length > 1 ? puntosImpl : null} anclajes={puntosImpl.length ? puntosImpl : null}
                               onClic={marcando ? (p) => { void marcar(p); } : null} clicSoloEscaneo />
                ) : (
                    <CasoCAD angosta={false} carpeta={carpeta} onCarpeta={setCarpeta} catalogo={catalogo} error={errorCaso}
                             cargando={leyendo} subiendo={subiendo} abierta={null}
                             onCatalogar={() => void catalogar()} onSubir={(a) => void subir(a)}
                             onNuevo={() => { setCasoSubido(null); setCatalogo(null); setEncia(null); setImplantes([]); }}
                             onAbrir={(p) => void abrir(p)} />
                )}
            </div>
        </div>
    );
}
