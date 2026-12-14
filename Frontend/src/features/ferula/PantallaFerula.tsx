/**
 * LA FÉRULA (`?pantalla=ferula`): de la arcada escaneada a la férula estanca, en cuatro pasos.
 *
 * 1. La arcada y su antagonista, del caso (`catalogar` + `abrir_malla`).
 * 2. El eje de inserción y el borde: el Motor los PROPONE (`ferula_propuesta`) y se confirman o se corrigen. El borde se
 *    puede marcar a mano, clic a clic sobre la arcada, en orden.
 * 3. Las cotas, todas tipeadas y con su fuente. No hay valores por defecto: separador, retención, espesores y mínimo
 *    del material dependen del material y de la indicación, y un número con pinta clínica que nadie eligió es más
 *    peligroso que un campo vacío (el Motor se niega sin fuente).
 * 4. Diseñar (`ferula`): la pantalla muestra lo que el Motor MIDIÓ sobre la malla, con sus avisos tal cual, y el STL.
 *
 * El enfoque (bloqueo, separador, espesor oclusal y periférico, borde, impronta del antagonista) es el del módulo de
 * férulas de un CAD de laboratorio; los valores no se toman de ningún programa.
 */
import { useMemo, useState } from 'react';
import { VolverAlDiseno } from '../navegacion/pantallas';
import { archivoDelMotor, pedir, subirAlMotor, type Catalogo, type FerulaDisenada, type FerulaPropuesta, type MallaAbierta, type MedidaMordida, type MordidaAsentada,
    type PiezaCaso } from '../../motor';
import { CasoCAD } from '../diseno/CasoCAD';
import { LienzoCAD } from '../diseno/LienzoCAD';
import { BotonGuia, GuiaTrabajo, useGuiaAbierta } from '../tour/GuiaTrabajo';
import { LECCIONES_FERULA, pasoFerula, type ProgresoFerula } from '../tour/leccionesFerula';

const COTAS: { k: string; etiqueta: string; ayuda: string }[] = [
    { k: 'separador_mm', etiqueta: 'Separador', ayuda: 'espacio entre el diente y el intradós' },
    { k: 'retencion_mm', etiqueta: 'Retención', ayuda: 'cuánto entra bajo el ecuador (0 = todo bloqueado)' },
    { k: 'espesor_oclusal_mm', etiqueta: 'Espesor oclusal', ayuda: 'en vertical, sobre las cúspides' },
    { k: 'espesor_periferico_mm', etiqueta: 'Espesor periférico', ayuda: 'en horizontal, las paredes' },
    { k: 'impronta_mm', etiqueta: 'Impronta', ayuda: 'cuánto se hunde el antagonista (0 = sólo apoya)' },
    { k: 'espesor_minimo_mm', etiqueta: 'Mínimo del material', ayuda: 'por debajo de esto no aprueba' },
];

const archivo = (p: PiezaCaso) => p.ruta.split('/').pop() ?? p.ruta;
const esMalla = (p: PiezaCaso) => /\.(stl|ply|obj)$/i.test(p.ruta);
const num = (t: string) => Number(t.replace(',', '.') || '0');
const mm = (x: number | null | undefined, d = 2) => (x == null ? '—' : `${x.toFixed(d).replace('.', ',')} mm`);

function FilaMordida({ titulo, m }: { titulo: string; m: MedidaMordida }) {
    const lados = m.por_lado.izquierda != null ? ` (izq. ${m.por_lado.izquierda} · der. ${m.por_lado.derecha ?? 0})` : '';
    return (
        <div>
            <span className="font-semibold">{titulo}:</span>{' '}
            {m.penetracion_max_mm >= 0.0005 ? `metidas ${mm(m.penetracion_max_mm, 3)}` : m.holgura_min_mm >= 0.0005 ? `holgura ${mm(m.holgura_min_mm, 3)}` : 'tocando'}
            {' · '}{m.puntos_en_contacto} puntos en contacto{lados}
        </div>
    );
}

export function PantallaFerula() {
    const [carpeta, setCarpeta] = useState(() => localStorage.getItem('cad.carpeta') ?? '');
    const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
    const [errorCaso, setErrorCaso] = useState<string | null>(null);
    const [leyendo, setLeyendo] = useState(false);
    const [subiendo, setSubiendo] = useState<string | null>(null);
    const [casoSubido, setCasoSubido] = useState<string | null>(null);
    const [arcada, setArcada] = useState<{ pieza: PiezaCaso; malla: MallaAbierta } | null>(null);
    const [antagonista, setAntagonista] = useState<MallaAbierta | null>(null);
    const [rutaAntagonista, setRutaAntagonista] = useState('');
    // sin número de entrada: cuánto bajar desde las cúspides lo decide el técnico (no hay una cifra publicada que valga para todos)
    const [profundidad, setProfundidad] = useState('');
    const [eje, setEje] = useState<[number, number, number] | null>(null);
    const [ejeDeDonde, setEjeDeDonde] = useState('');
    const [borde, setBorde] = useState<number[][]>([]);
    const [marcando, setMarcando] = useState(false);
    const [angulo, setAngulo] = useState('');
    const [alisado, setAlisado] = useState({ base: '', superior: '' });
    // la fresa del intradós (férula fresada); vacío = impresa, sin compensar
    const [fresa, setFresa] = useState('');
    // la SONRISA REMOVIBLE: la cara de afuera es el encerado de esta arcada (armado en «Encerado»), donde deja más que el espesor
    const [conEncerado, setConEncerado] = useState(false);
    /** Si la sonrisa choca con el antagonista en la mordida escaneada: cortar el encerado contra él, o abrir la mordida. */
    const [contraAntagonista, setContraAntagonista] = useState<'cortar' | 'adaptar' | 'abrir'>('cortar');
    const [aplanar, setAplanar] = useState<number[][]>([]);
    const [marcandoAplanado, setMarcandoAplanado] = useState(false);
    // la rampa canina: dos clics SOBRE LA FÉRULA ya diseñada (donde apoya el canino y hacia dónde va en la lateralidad)
    const [rampa, setRampa] = useState<number[][]>([]);
    const [marcandoRampa, setMarcandoRampa] = useState(false);
    const [rampaCotas, setRampaCotas] = useState({ angulo: '', ancho: '', fuente: '' });
    // comprobar con el articulador (opcional): el montaje y los cóndilos, todos tipeados con su fuente
    const [conArt, setConArt] = useState(false);
    // cerrar el antagonista girando sobre los cóndilos (usa el montaje de abajo); con apertura incisal, hasta esa
    const [porArco, setPorArco] = useState(false);
    const [aperturaInc, setAperturaInc] = useState('');
    const [art, setArt] = useState({ en: 'mandibula', bonwill: '', balkwill: '', fMontaje: '', guia: '', bennett: '', fCondilos: '', recorrido: '' });
    const [cotas, setCotas] = useState<Record<string, string>>({});
    const [fuente, setFuente] = useState('');
    const [ocupado, setOcupado] = useState<string | null>(null);
    const [aviso, setAviso] = useState<string[]>([]);
    const [ferula, setFerula] = useState<FerulaDisenada | null>(null);
    const [mordida, setMordida] = useState<MordidaAsentada | null>(null);

    const piezas = useMemo(() => (catalogo ? [...catalogo.identificadas, ...catalogo.sin_identificar] : []), [catalogo]);
    const olvidarDiseno = () => { setFerula(null); setAviso([]); };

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
        setArcada({ pieza: p, malla: r.resultado });
        setEje(null); setBorde([]); setMarcando(false); olvidarDiseno();
    };
    const abrirAntagonista = async (ruta: string) => {
        olvidarDiseno();
        setRutaAntagonista(ruta);
        if (!ruta) { setAntagonista(null); return; }
        setOcupado('Abriendo el antagonista…');
        const r = await pedir<MallaAbierta>('abrir_malla', { ruta });
        setOcupado(null);
        setMordida(null);
        if (r.ok) setAntagonista(r.resultado); else { setAviso([r.error]); setRutaAntagonista(''); setAntagonista(null); }
    };
    // La mordida: el antagonista se mueve en el Motor (todo lo que sigue lo usa así) y se cambia la vista.
    const asentar = async (modo: 'bajar' | 'apoyar') => {
        if (!arcada || !antagonista) return;
        setOcupado(modo === 'apoyar' ? 'Apoyando la mordida…' : 'Bajando hasta el contacto…'); olvidarDiseno();
        const r = await pedir<MordidaAsentada>('asentar_mordida', {
            malla: arcada.malla.malla, antagonista: antagonista.malla, eje: eje ?? undefined, modo, aplicar: true,
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setMordida(r.resultado);
        const archivoNuevo = r.resultado.archivo;
        if (r.resultado.aplicada && archivoNuevo) setAntagonista((a) => (a ? { ...a, archivo: archivoNuevo } : a));
    };
    const proponer = async () => {
        if (!arcada) return;
        setOcupado('Proponiendo eje y borde…'); olvidarDiseno();
        const r = await pedir<FerulaPropuesta>('ferula_propuesta', {
            malla: arcada.malla.malla, antagonista: antagonista?.malla, eje: eje ?? undefined,
            profundidad_mm: Number(profundidad.replace(',', '.')), ...(conEncerado ? { encerado: true } : {}),
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos);
        if (r.resultado.aprueba && r.resultado.eje && r.resultado.borde) {
            setEje(r.resultado.eje); setEjeDeDonde(r.resultado.eje_de_donde ?? ''); setBorde(r.resultado.borde); setMarcando(false);
        }
    };
    // la rampa desde el camino del canino: con el primer clic (donde apoya) y el montaje y los cóndilos de abajo
    const [propRampa, setPropRampa] = useState({ movimiento: 'lateral_derecha', recorrido: '', sobra: '', fuente: '' });
    const proponerRampa = async () => {
        if (!arcada || !antagonista || rampa.length < 1) return;
        setOcupado(rampaCotas.ancho.trim() ? 'Siguiendo el canino y comprobando la rampa con el articulador (varios diseños)…' : 'Siguiendo el canino con el articulador…');
        const r = await pedir<{ aprueba: boolean; avisos: string[]; puntos?: number[][]; largo_mm?: number; largo_camino_mm?: number;
                                comprobacion?: { declarada: { separa: boolean }; sobra_que_separa_mm: number | null } }>('rampa_propuesta', {
            malla: arcada.malla.malla, antagonista: antagonista.malla, en: art.en, punto: rampa[0],
            articulador: { montaje: { lado_bonwill_mm: num(art.bonwill), angulo_balkwill_grados: num(art.balkwill), fuente: art.fMontaje },
                condilos: { izquierdo: { guia_grados: num(art.guia), bennett_grados: num(art.bennett) },
                            derecho: { guia_grados: num(art.guia), bennett_grados: num(art.bennett) }, fuente: art.fCondilos } },
            movimiento: propRampa.movimiento, recorrido_mm: num(propRampa.recorrido), angulo_grados: num(rampaCotas.angulo),
            sobra_mm: num(propRampa.sobra), fuente: propRampa.fuente,
            // con el ancho, el Motor la diseña y la comprueba (los vecinos del canino también la montan)
            ...(rampaCotas.ancho.trim() ? { ancho_mm: num(rampaCotas.ancho), fuente_rampa: rampaCotas.fuente } : {}),
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setAviso(r.resultado.avisos.length ? r.resultado.avisos
            : [`Rampa propuesta: el canino recorre ${mm(r.resultado.largo_camino_mm ?? null)} sobre la férula; la rampa mide ${mm(r.resultado.largo_mm ?? null)}. ${r.resultado.comprobacion ? 'Comprobada con el articulador: lo de atrás se separa hasta el final.' : 'Sin el ancho de la rampa no se comprueba: los dientes vecinos también la montan.'}`]);
        if (r.resultado.aprueba && r.resultado.puntos) { setRampa(r.resultado.puntos); setMarcandoRampa(false); }
    };
    const disenar = async () => {
        if (!arcada || !eje) return;
        const c: Record<string, unknown> = { fuente, angulo_bloqueo_grados: num(angulo),
                                             suavizado_base_mm: num(alisado.base), suavizado_superior_mm: num(alisado.superior), fresa_mm: num(fresa) };
        for (const { k } of COTAS) c[k] = Number((cotas[k] ?? '').replace(',', '.'));
        setOcupado('Diseñando la férula (unos segundos por arcada)…'); setFerula(null);
        const r = await pedir<FerulaDisenada>('ferula', {
            malla: arcada.malla.malla, antagonista: antagonista?.malla, eje, borde, cotas: c,
            ...(aplanar.length === 2 ? { aplanar: { puntos: aplanar } } : {}),
            ...(conEncerado ? { encerado: true, contra_antagonista: contraAntagonista } : {}),
            ...(rampa.length === 2 ? { rampa: { puntos: rampa, angulo_grados: num(rampaCotas.angulo), ancho_mm: num(rampaCotas.ancho), fuente: rampaCotas.fuente } } : {}),
            ...(porArco && antagonista ? { cierre: {
                en: art.en, montaje: { lado_bonwill_mm: num(art.bonwill), angulo_balkwill_grados: num(art.balkwill), fuente: art.fMontaje },
                ...(aperturaInc.trim() !== '' ? { apertura_incisal_mm: num(aperturaInc) } : {}) } } : {}),
            ...(conArt && antagonista ? { articulador: {
                en: art.en, recorrido_mm: num(art.recorrido),
                montaje: { lado_bonwill_mm: num(art.bonwill), angulo_balkwill_grados: num(art.balkwill), fuente: art.fMontaje },
                condilos: { izquierdo: { guia_grados: num(art.guia), bennett_grados: num(art.bennett) },
                            derecho: { guia_grados: num(art.guia), bennett_grados: num(art.bennett) }, fuente: art.fCondilos } } } : {}),
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setFerula(r.resultado); setAviso(r.resultado.avisos);
    };

    const cotasCompletas = COTAS.every(({ k }) => (cotas[k] ?? '').trim() !== '' && Number.isFinite(Number(cotas[k].replace(',', '.'))));
    const cotasListas = cotasCompletas && fuente.trim() !== '';
    const [guia, setGuia] = useGuiaAbierta('ferula');
    const progresoGuia: ProgresoFerula = {
        archivos: piezas.length > 0, arcada: !!arcada, antagonista: !!antagonista, mordidaAsentada: !!mordida, eje: !!eje,
        puntosBorde: borde.length, cotasCompletas, fuente: fuente.trim() !== '', disenada: !!ferula, aprueba: !!ferula?.aprueba,
    };
    const curva = borde.length > 1 ? [...borde, borde[0]] : null;

    return (
        <div className="h-screen flex bg-app text-ink text-[13px]">
            <div className="w-[360px] shrink-0 p-4 space-y-3 overflow-auto border-r border-line">
                <VolverAlDiseno actual="ferula" />
                <div className="flex items-center gap-2">
                    <div className="flex-1 font-extrabold text-[16px]">Férula</div>
                    <BotonGuia abierta={guia} onClick={() => setGuia(!guia)} />
                </div>

                {!arcada && <div className="text-muted">Elegí la arcada sobre la que va la férula (la que la lleva, no la de enfrente).</div>}

                {arcada && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">1 · Arcada y antagonista</div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted truncate flex-1" title={arcada.pieza.ruta}>Arcada: {archivo(arcada.pieza)}</span>
                            <button onClick={() => { setArcada(null); setAntagonista(null); setRutaAntagonista(''); olvidarDiseno(); }}
                                    className="h-7 px-2 rounded-md border border-line">Cambiar</button>
                        </div>
                        <select id="ferula-antagonista" value={rutaAntagonista}
                                onChange={(e) => void abrirAntagonista(e.target.value)}
                                className="w-full h-7 rounded-md bg-app border border-line px-1">
                            <option value="">Antagonista: ninguno (sin impronta)</option>
                            {piezas.filter((p) => esMalla(p) && p.ruta !== arcada.pieza.ruta).map((p) => <option key={p.ruta} value={p.ruta}>{archivo(p)} · {p.etiqueta}</option>)}
                        </select>
                        {antagonista && <div className="text-muted">Antagonista abierto: {antagonista.malla}</div>}
                        {antagonista && (
                            <div className="space-y-1.5 pt-1">
                                <div className="flex gap-1.5">
                                    <button onClick={() => void asentar('bajar')} disabled={!!ocupado}
                                            title="Lo corre por el eje de cierre hasta tocar: quita lo que vino metido sin girar"
                                            className="h-7 px-2 rounded-md border border-line disabled:opacity-40">Bajar hasta tocar</button>
                                    <button onClick={() => void asentar('apoyar')} disabled={!!ocupado}
                                            title="Baja y gira sobre los contactos hasta quedar apoyado en tres"
                                            className="h-7 px-2 rounded-md border border-line disabled:opacity-40">Apoyar la mordida</button>
                                </div>
                                {mordida?.antes && mordida.despues && (
                                    <div className="text-[12px] space-y-0.5">
                                        <FilaMordida titulo="Como vino" m={mordida.antes} />
                                        <FilaMordida titulo="Ahora" m={mordida.despues} />
                                        <div className="text-muted">
                                            {(mordida.subio_mm ?? 0) >= 0 ? 'Se separó' : 'Se acercó'} {mm(Math.abs(mordida.subio_mm ?? 0), 3)} por el eje
                                            {mordida.modo === 'apoyar' && <> y giró {(mordida.giro_grados ?? 0).toFixed(2).replace('.', ',')}°</>}.
                                            {mordida.eje_de_donde && <> Eje: {mordida.eje_de_donde}.</>}
                                        </div>
                                        {mordida.avisos.map((t) => <div key={t} className="text-aviso">{t}</div>)}
                                    </div>
                                )}
                            </div>
                        )}
                    </div>
                )}

                {arcada && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">2 · Eje y borde</div>
                        <label className="flex gap-1.5 items-start" title="la cara de afuera pasa a ser el encerado de esta misma arcada (armalo antes en «Encerado»): una cáscara estética que entra a presión. Tildalo ANTES de Proponer: cerca del encerado el borde baja hasta su borde cervical. Donde el encerado deja menos que el separador más el espesor, manda el espesor">
                            <input id="ferula-encerado" type="checkbox" checked={conEncerado}
                                   onChange={(e) => { setConEncerado(e.target.checked); olvidarDiseno(); }} className="mt-0.5" />
                            <span className="flex-1"><b>Sonrisa removible</b>: por fuera, el encerado de esta arcada</span>
                        </label>
                        {conEncerado && (
                            <label className="flex gap-1.5 items-center" title="Si el encerado pasa del antagonista en la mordida escaneada: cortarlo contra él (la mordida queda como está; nunca baja del espesor mínimo) o abrir la mordida hasta que entre">
                                <span className="text-muted">Si choca con el antagonista</span>
                                <select id="ferula-contra-antagonista" value={contraAntagonista}
                                        onChange={(e) => { setContraAntagonista(e.target.value as 'cortar' | 'adaptar' | 'abrir'); olvidarDiseno(); }}
                                        className="flex-1 h-7 rounded-md border border-line bg-surface px-1">
                                    <option value="cortar">cortar el encerado</option>
                                    <option value="adaptar">bajar la anatomía (adaptar)</option>
                                    <option value="abrir">abrir la mordida</option>
                                </select>
                            </label>
                        )}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Bajo las cúspides</span>
                            <input id="ferula-profundidad" value={profundidad} placeholder="mm" onChange={(e) => setProfundidad(e.target.value)}
                                   className="w-14 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                            <span className="text-muted">mm</span>
                            <button id="ferula-proponer" disabled={!!ocupado || profundidad.trim() === ''} title={profundidad.trim() === '' ? 'Completá cuántos mm bajo las cúspides' : undefined} onClick={() => void proponer()}
                                    className="ml-auto h-7 px-2 rounded-md bg-acento text-white font-bold disabled:opacity-50">Proponer</button>
                        </div>
                        {eje && (
                            <div className="flex gap-1.5 items-center">
                                <span className="tabular-nums text-muted truncate" title={ejeDeDonde}>
                                    Eje ({eje.map((x) => x.toFixed(2)).join(', ')})
                                </span>
                                <button onClick={() => { setEje([-eje[0], -eje[1], -eje[2]] as [number, number, number]); olvidarDiseno(); }}
                                        className="ml-auto h-7 px-2 rounded-md border border-line">Invertir</button>
                            </div>
                        )}
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted">Borde: {borde.length ? `${borde.length} puntos` : 'sin marcar'}</span>
                            <button id="ferula-marcar" onClick={() => { if (!marcando) setBorde([]); setMarcando(!marcando); olvidarDiseno(); }}
                                    className={`ml-auto h-7 px-2 rounded-md border ${marcando ? 'border-acento text-acento font-bold' : 'border-line'}`}>
                                {marcando ? 'Listo' : 'Marcar a mano'}
                            </button>
                            {marcando && borde.length > 0 && (
                                <button onClick={() => setBorde((b) => b.slice(0, -1))} className="h-7 px-2 rounded-md border border-line">Deshacer</button>
                            )}
                        </div>
                        {marcando && <div className="text-muted">Clic sobre la arcada, en orden, dando la vuelta: el borde se cierra solo.</div>}
                        {!eje && <div className="text-muted">Sin eje no se diseña: «Proponer» lo deduce del plano de la arcada y del antagonista.</div>}
                    </div>
                )}

                {arcada && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                        <div className="font-bold">3 · Cotas</div>
                        <div className="text-muted">Sin valores por defecto: cada una sale del material y de la indicación.</div>
                        {COTAS.map(({ k, etiqueta, ayuda }) => (
                            <div key={k} className="flex gap-1.5 items-center" title={ayuda}>
                                <span className="text-muted flex-1">{etiqueta}</span>
                                <input id={`ferula-${k}`} value={cotas[k] ?? ''} placeholder="mm"
                                       onChange={(e) => { setCotas((c) => ({ ...c, [k]: e.target.value })); olvidarDiseno(); }}
                                       className="w-20 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                            </div>
                        ))}
                        <div className="flex gap-1.5 items-center" title="conicidad del bloqueo respecto del eje; vacío = 0 (paredes paralelas)">
                            <span className="text-muted flex-1">Ángulo de bloqueo</span>
                            <input id="ferula-angulo" value={angulo} placeholder="0"
                                   onChange={(e) => { setAngulo(e.target.value); olvidarDiseno(); }}
                                   className="w-20 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                            <span className="text-muted">°</span>
                        </div>
                        {([['base', 'Alisado de la base', 'radio de la bola: la férula deja de entrar en troneras y surcos más finos (cambia el asiento, no el espesor); vacío = sin alisar'],
                           ['superior', 'Alisado de arriba', 'radio de la bola: rellena surcos y valles de la cara oclusal (sólo agrega); vacío = sin alisar']] as const).map(([k, etiqueta, ayuda]) => (
                            <div key={k} className="flex gap-1.5 items-center" title={ayuda}>
                                <span className="text-muted flex-1">{etiqueta}</span>
                                <input id={`ferula-alisado-${k}`} value={alisado[k]} placeholder="0"
                                       onChange={(e) => { setAlisado((a) => ({ ...a, [k]: e.target.value })); olvidarDiseno(); }}
                                       className="w-20 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                <span className="text-muted">mm</span>
                            </div>
                        ))}
                        <div className="flex gap-1.5 items-center" title="diámetro de la fresa que talla el intradós: donde no entra (puntas de cúspide, bordes vivos) se alivia para que la férula asiente; vacío = impresa">
                            <span className="text-muted flex-1">Fresa del intradós (Ø)</span>
                            <input id="ferula-fresa" value={fresa} placeholder="impresa"
                                   onChange={(e) => { setFresa(e.target.value); olvidarDiseno(); }}
                                   className="w-20 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                            <span className="text-muted">mm</span>
                        </div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted flex-1">Aplanar el posterior: {aplanar.length === 2 ? 'marcado' : 'no'}</span>
                            <button id="ferula-aplanar" onClick={() => { setAplanar([]); setMarcandoAplanado(!marcandoAplanado); setMarcando(false); olvidarDiseno(); }}
                                    className={`h-7 px-2 rounded-md border ${marcandoAplanado ? 'border-acento text-acento font-bold' : 'border-line'}`}>
                                {marcandoAplanado ? 'Cancelar' : aplanar.length === 2 ? 'Quitar' : 'Marcar'}
                            </button>
                        </div>
                        {marcandoAplanado && <div className="text-muted">Dos clics sobre la arcada, uno de cada lado, donde empiezan los posteriores.</div>}
                        <div className="flex gap-1.5 items-center" title="Se marca sobre la férula ya diseñada: primer clic donde apoya el canino de enfrente, segundo hacia donde va en la lateralidad. La cara sube con la inclinación declarada, sin pasar la mordida estática">
                            <span className="text-muted flex-1">Rampa canina: {rampa.length === 2 ? 'marcada' : 'no'}</span>
                            <button id="ferula-rampa" disabled={!ferula?.archivo && rampa.length < 2}
                                    onClick={() => { setRampa([]); setMarcandoRampa(!marcandoRampa); setMarcando(false); setMarcandoAplanado(false); }}
                                    className={`h-7 px-2 rounded-md border disabled:opacity-40 ${marcandoRampa ? 'border-acento text-acento font-bold' : 'border-line'}`}>
                                {marcandoRampa ? 'Cancelar' : rampa.length === 2 ? 'Quitar' : 'Marcar'}
                            </button>
                        </div>
                        {marcandoRampa && <div className="text-muted">Dos clics sobre la férula: donde apoya el canino y hacia dónde se va. O uno solo y «Proponer con el articulador» (cargar el montaje y los cóndilos abajo).</div>}
                        {rampa.length >= 1 && antagonista && (conArt || porArco) && (
                            <div className="space-y-1 p-2 rounded-md border border-line">
                                <div className="flex gap-1.5 items-center">
                                    <select id="ferula-prop-mov" value={propRampa.movimiento} onChange={(e) => setPropRampa((x) => ({ ...x, movimiento: e.target.value }))}
                                            className="h-7 rounded-md bg-app border border-line px-1">
                                        <option value="lateral_derecha">lateralidad derecha</option><option value="lateral_izquierda">lateralidad izquierda</option>
                                    </select>
                                    <input id="ferula-prop-recorrido" value={propRampa.recorrido} placeholder="mm" onChange={(e) => setPropRampa((x) => ({ ...x, recorrido: e.target.value }))}
                                           className="w-12 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" title="recorrido lateral" />
                                    <input id="ferula-prop-sobra" value={propRampa.sobra} placeholder="sobra" onChange={(e) => setPropRampa((x) => ({ ...x, sobra: e.target.value }))}
                                           className="w-14 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" title="cuánto más larga que el camino del canino (mm)" />
                                </div>
                                <input id="ferula-prop-fuente" value={propRampa.fuente} placeholder="fuente de la sobra (protocolo del lab)" onChange={(e) => setPropRampa((x) => ({ ...x, fuente: e.target.value }))}
                                       className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                                {rampaCotas.angulo.trim() === '' && <div className="text-muted">Falta el ángulo de la rampa (el campo «°» de abajo, se usa para seguir al canino sobre ella).</div>}
                                <button id="ferula-prop-rampa" disabled={!!ocupado || !propRampa.fuente.trim() || propRampa.recorrido.trim() === '' || propRampa.sobra.trim() === '' || rampaCotas.angulo.trim() === ''} onClick={() => void proponerRampa()}
                                        className="w-full h-7 rounded-md border border-acento text-acento font-bold disabled:opacity-40">Proponer con el articulador</button>
                            </div>
                        )}
                        <label className="flex gap-2 items-center cursor-pointer" title="Mueve la mandíbula con la férula puesta y mide si lo que no es rampa se separa en la lateralidad. Necesita el antagonista y las dos arcadas completas">
                            <input id="ferula-articulador" type="checkbox" disabled={!antagonista} checked={conArt} onChange={(e) => setConArt(e.target.checked)} />
                            <span className={antagonista ? '' : 'text-muted'}>Comprobar con el articulador</span>
                        </label>
                        <label className="flex gap-2 items-center cursor-pointer" title="El antagonista cierra girando sobre el eje de los cóndilos, como la boca, en vez de bajar recto. Usa el montaje (Bonwill, Balkwill) de abajo">
                            <input id="ferula-arco" type="checkbox" disabled={!antagonista} checked={porArco} onChange={(e) => setPorArco(e.target.checked)} />
                            <span className={antagonista ? '' : 'text-muted'}>Cerrar por el arco del articulador</span>
                        </label>
                        {porArco && antagonista && (
                            <div className="flex gap-1.5 items-center">
                                <span className="text-muted flex-1">Apertura incisal (vacío = hasta el contacto)</span>
                                <input id="ferula-apertura" value={aperturaInc} placeholder="mm" onChange={(e) => setAperturaInc(e.target.value)}
                                       className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                <span className="text-muted w-6">mm</span>
                            </div>
                        )}
                        {(conArt || porArco) && antagonista && (
                            <div className="space-y-1">
                                <div className="flex gap-1.5 items-center">
                                    <span className="text-muted flex-1">La férula va en</span>
                                    <select id="ferula-art-en" value={art.en} onChange={(e) => setArt((a) => ({ ...a, en: e.target.value }))}
                                            className="h-7 rounded-md bg-app border border-line px-1">
                                        <option value="mandibula">la mandíbula</option><option value="maxilar">el maxilar</option>
                                    </select>
                                </div>
                                {([['bonwill', 'Lado de Bonwill', 'mm'], ['balkwill', 'Ángulo de Balkwill', '°'], ['guia', 'Guía condílea', '°'],
                                   ['bennett', 'Ángulo de Bennett', '°'], ['recorrido', 'Recorrido lateral', 'mm']] as const).map(([k, et, u]) => (
                                    <div key={k} className="flex gap-1.5 items-center">
                                        <span className="text-muted flex-1">{et}</span>
                                        <input id={`ferula-art-${k}`} value={art[k]} placeholder={u} onChange={(e) => setArt((a) => ({ ...a, [k]: e.target.value }))}
                                               className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                        <span className="text-muted w-6">{u}</span>
                                    </div>
                                ))}
                                <input id="ferula-art-fmontaje" value={art.fMontaje} placeholder="fuente del montaje (Bonwill, Balkwill)" onChange={(e) => setArt((a) => ({ ...a, fMontaje: e.target.value }))}
                                       className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                                <input id="ferula-art-fcondilos" value={art.fCondilos} placeholder="fuente de la guía y el Bennett (registro del paciente)" onChange={(e) => setArt((a) => ({ ...a, fCondilos: e.target.value }))}
                                       className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                            </div>
                        )}
                        {rampa.length >= 1 && (
                            <div className="flex gap-1.5 items-center">
                                <input id="ferula-rampa-angulo" value={rampaCotas.angulo} placeholder="°" onChange={(e) => setRampaCotas((r) => ({ ...r, angulo: e.target.value }))}
                                       className="w-12 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                <span className="text-muted">°</span>
                                <input id="ferula-rampa-ancho" value={rampaCotas.ancho} placeholder="ancho" onChange={(e) => setRampaCotas((r) => ({ ...r, ancho: e.target.value }))}
                                       className="w-14 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                <span className="text-muted">mm</span>
                                <input id="ferula-rampa-fuente" value={rampaCotas.fuente} placeholder="fuente de la inclinación" onChange={(e) => setRampaCotas((r) => ({ ...r, fuente: e.target.value }))}
                                       className="flex-1 min-w-0 h-7 rounded-md bg-app border border-line px-1.5" />
                            </div>
                        )}
                        <input id="ferula-fuente" value={fuente} placeholder="Fuente (IFU del material, literatura…)"
                               onChange={(e) => { setFuente(e.target.value); olvidarDiseno(); }}
                               className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        <button id="ferula-disenar" disabled={!!ocupado || !eje || borde.length < 3 || !cotasListas || (conArt && art.recorrido.trim() === '')}
                                onClick={() => void disenar()}
                                className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">4 · Diseñar</button>
                    </div>
                )}

                {ocupado && <div className="text-muted">{ocupado}</div>}
                {aviso.length > 0 && (
                    <div id="ferula-avisos" className={`p-2 rounded-md border ${ferula?.aprueba ? 'border-green-600' : 'border-amber-500'}`}>
                        {ferula && <div className="font-semibold">{ferula.aprueba ? 'La férula aprueba' : 'La férula NO aprueba'}</div>}
                        {aviso.map((a) => <div key={a} className="text-[12px] mt-1">· {a}</div>)}
                    </div>
                )}
                {ferula?.espesor && (
                    <div id="ferula-medidas" className="p-3 rounded-xl bg-surface border border-line space-y-1 tabular-nums">
                        {!aviso.length && <div className="font-semibold text-green-700">La férula aprueba</div>}
                        <div className="font-bold">Medido sobre la malla</div>
                        <div>Espesor, lo más fino: {mm(ferula.espesor.min_mm)} (mín. del material {mm(ferula.espesor.minimo_mm, 1)})</div>
                        {!!ferula.espesor.donde_bajo_minimo?.length && <div id="ferula-finos" className="text-riesgo">{ferula.espesor.bajo_minimo} {ferula.espesor.bajo_minimo === 1 ? 'punto' : 'puntos'} bajo el mínimo, marcados en la vista{ferula.espesor.donde_bajo_minimo.length < ferula.espesor.bajo_minimo ? ` (los ${ferula.espesor.donde_bajo_minimo.length} más finos)` : ''}</div>}
                        <div>Espesor oclusal (mediana): {mm(ferula.espesor.oclusal_mediana_mm)}</div>
                        <div>Separador (mediana): {mm(ferula.separador?.mediana_mm)}</div>
                        <div>Entra en la retención: {mm(ferula.retencion?.entra_mm)} (permitido {mm(ferula.retencion?.permitida_mm)})</div>
                        {ferula.antagonista?.cortado && (
                            <div id="ferula-cortado">Encerado {ferula.antagonista.cortado.modo === 'adaptar' ? 'bajado en degradé' : 'cortado'} contra el antagonista: hasta {mm(ferula.antagonista.cortado.mm_max)} en {ferula.antagonista.cortado.area_mm2.toFixed(1).replace('.', ',')} mm²</div>
                        )}
                        {ferula.antagonista && (
                            <div>Antagonista{ferula.antagonista.modo === 'arco' ? ' (por el arco, en los incisivos)' : ''}: {ferula.antagonista.apertura_mm >= 0 ? 'abre' : 'cierra'} {mm(Math.abs(ferula.antagonista.apertura_mm))}{ferula.antagonista.arco ? ` · giro ${ferula.antagonista.arco.giro_grados.toFixed(2)}°` : ' para dejar la impronta'}</div>
                        )}
                        {ferula.encerado && (
                            <div id="ferula-encerado-resultado">Encerado ({ferula.encerado.piezas} piezas): {ferula.encerado.copia_p95_mm != null
                                ? `la cara de afuera lo copia a ${(1000 * ferula.encerado.copia_p95_mm).toFixed(0)} µm (p95)`
                                : 'no pasa del espesor en ningún lado'}{ferula.encerado.sobresale_max_mm > 0
                                ? ` · donde deja menos que el espesor, la cáscara lo pasa hasta ${mm(ferula.encerado.sobresale_max_mm)}` : ''}</div>
                        )}
                        {ferula.aplanado && <div>Posterior aplanado: sube hasta {mm(ferula.aplanado.subio_max_mm)}</div>}
                        {ferula.desoclusion && (['lateral_izquierda', 'lateral_derecha'] as const).map((k) => {
                            const d = ferula.desoclusion![k];
                            return (
                                <div key={k} id={`ferula-desoclusion-${k}`}>
                                    {k === 'lateral_izquierda' ? 'Lateralidad izquierda' : 'Lateralidad derecha'}: {d.resto_separado_desde_mm != null
                                        ? `lo que no es rampa se separa desde ${mm(d.resto_separado_desde_mm)} (al final, ${mm(d.separacion_al_final_mm)})`
                                        : `lo que no es rampa sigue tocando (${d.contactos_fuera_de_rampa_al_final} puntos al final)`}
                                </div>
                            );
                        })}
                        {ferula.rampa && <div id="ferula-rampa-resultado">Rampa canina: {ferula.rampa.angulo_grados}° en {mm(ferula.rampa.largo_mm)}, sube hasta {mm(ferula.rampa.sube_max_mm)}{ferula.rampa.topa_con_el_antagonista ? ' · cortada donde topaba con el antagonista' : ''}</div>}
                        {ferula.fresa && <div id="ferula-fresa-resultado">Fresa Ø {mm(ferula.fresa.diametro_mm, 1)}: {ferula.fresa.alivio_mm3 > 0
                            ? `alivia ${ferula.fresa.alivio_mm3.toFixed(1)} mm³ donde no entra (hasta ${mm(ferula.fresa.alivio_max_mm)} por fuera del intradós)`
                            : 'llega a todo el intradós, sin alivio'}</div>}
                        <div>Volumen: {ferula.volumen_mm3?.toFixed(0)} mm³ · {ferula.estanca ? 'estanca' : 'NO estanca'}</div>
                        <div className="text-muted text-[11px]">Cotas: {ferula.fuente}. Medido por Motor/ferula.py, a paso {mm(ferula.paso_mm, 1)}.</div>
                        {ferula.stl && <a id="ferula-stl" href={archivoDelMotor(ferula.stl)} download className="inline-block mt-1 text-acento font-bold">Descargar STL</a>}
                    </div>
                )}
            </div>

            {guia && <GuiaTrabajo titulo="Férula" lecciones={LECCIONES_FERULA} progreso={progresoGuia} sugerido={pasoFerula(progresoGuia)}
                                  onCerrar={() => setGuia(false)} />}

            <div className="flex-1 relative">
                {arcada ? (
                    <LienzoCAD url={archivoDelMotor(arcada.malla.archivo)} antagonista={antagonista ? archivoDelMotor(antagonista.archivo) : null}
                               pieza={ferula?.archivo ? archivoDelMotor(ferula.archivo) : null} margen={curva}
                               anclajes={marcando ? borde : marcandoRampa || rampa.length ? rampa : aplanar.length ? aplanar
                                   : ferula?.espesor?.donde_bajo_minimo?.length ? ferula.espesor.donde_bajo_minimo.map((q) => q.slice(0, 3)) : null}
                               onClic={marcando ? (p) => setBorde((b) => [...b, p])
                                   : marcandoAplanado ? (p) => setAplanar((a) => { const n = [...a, p]; if (n.length === 2) setMarcandoAplanado(false); return n; })
                                       : marcandoRampa ? (p) => setRampa((a) => { const n = [...a, p]; if (n.length === 2) setMarcandoRampa(false); return n; })
                                           : null} clicSoloEscaneo={!marcandoRampa} />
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
