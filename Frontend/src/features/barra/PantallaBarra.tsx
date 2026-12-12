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

    const olvidar = () => { setBarra(null); setAviso([]); };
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
        implantes: implantes.length, cotasListas, disenada: !!barra, aprueba: !!barra?.aprueba,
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
                    <LienzoCAD url={archivoDelMotor(encia.malla.archivo)} pieza={barra?.archivo ? archivoDelMotor(barra.archivo) : null}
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
