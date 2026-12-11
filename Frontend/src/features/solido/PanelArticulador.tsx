import { useEffect, useState } from 'react';
import { pedir, type Articulador } from '../../motor';

/** Lo que se carga en el panel. El montaje viene con los valores medios clásicos y su cita; los cóndilos, vacíos: son
 *  del paciente (registro de protrusiva, arco facial) o del articulador que use el laboratorio, y van con su fuente. */
const VACIO = {
    bonwill: '101.6', balkwill: '26',
    fuenteMontaje: 'Triángulo de Bonwill (equilátero, 4 pulgadas = 101,6 mm; Bonwill 1899) y ángulo de Balkwill (26°; Balkwill 1866): montaje por valores medios, sin arco facial',
    guiaI: '', guiaD: '', bennettI: '', bennettD: '', issI: '', issD: '', fuenteCondilos: '',
    protrusion: '4', latI: '4', latD: '4', retrusion: '',
    // la mesa incisal es opcional: vacía, guían los dientes; con valores y su fuente, el frente no baja menos que ella
    mesaInc: '', mesaLatI: '', mesaLatD: '', fuenteMesa: '',
    // con mesa: gana el giro que más abre (articulador físico) o manda la mesa y los dientes sólo se miden
    guiaMesa: 'la que mas abre' as 'la que mas abre' | 'mesa',
};
type Valores = typeof VACIO;

const MOV: [string, string][] = [['protrusion', 'Protrusión'], ['lateral_izquierda', 'Lateral izq.'], ['lateral_derecha', 'Lateral der.'], ['retrusion', 'Retrusión']];
const num = (x: string) => Number(x.replace(',', '.'));

/** El montaje (con la mesa, si se cargó) y los recorridos, como los pide el Motor: los usan este panel y el ajuste de la
 *  corona contra los movimientos. */
export function montajeYRecorridos(v: Partial<Valores>) {
    const x = { ...VACIO, ...v };
    const conMesa = [x.mesaInc, x.mesaLatI, x.mesaLatD, x.fuenteMesa].some((c) => c.trim() !== '');
    return {
        montaje: { lado_bonwill_mm: num(x.bonwill), angulo_balkwill_grados: num(x.balkwill), fuente: x.fuenteMontaje,
                   ...(conMesa ? { mesa: { inclinacion_grados: num(x.mesaInc), lateral_izquierda_grados: num(x.mesaLatI),
                                           lateral_derecha_grados: num(x.mesaLatD), fuente: x.fuenteMesa, guia: x.guiaMesa } } : {}) },
        recorridos: { protrusion: num(x.protrusion || '4'), lateral_izquierda: num(x.latI || '4'), lateral_derecha: num(x.latD || '4'),
                      ...(x.retrusion.trim() && num(x.retrusion) > 0 ? { retrusion: num(x.retrusion) } : {}) },
    };
}
const mm = (x: number) => `${x.toFixed(2).replace('.', ',')} mm`;

/** El articulador virtual sobre la pieza de «Sólido». El Motor decide todo (`articulador`); acá se piden los valores,
 *  se muestran sus avisos tal cual y se elige qué pose del recorrido dibujar. */
export function PanelArticulador({ malla, antagonista, fdi, posiciones, deshabilitado, onResultado, onPose }: {
    malla: string; antagonista: string; fdi: number; posiciones: Float32Array; deshabilitado: boolean;
    onResultado: (r: Articulador | null) => void;
    /** La matriz 4×4 (filas) de la ARCADA DE ENFRENTE en el paso elegido, o null para dejarla en céntrica. */
    onPose: (m: number[] | null) => void;
}) {
    const [v, setV] = useState<Valores>(() => {
        try { return { ...VACIO, ...JSON.parse(localStorage.getItem('cad.articulador') ?? '{}') }; } catch { return VACIO; }
    });
    useEffect(() => { try { localStorage.setItem('cad.articulador', JSON.stringify(v)); } catch { /* sin almacenamiento */ } }, [v]);
    const [r, setR] = useState<Articulador | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [simulando, setSimulando] = useState(false);
    const [mov, setMov] = useState('protrusion');
    const [paso, setPaso] = useState(0);

    // la pose que se dibuja: la de la mandíbula; si la que se mueve es la malla del diseño, se invierte (lo que se ve
    // es el movimiento relativo)
    useEffect(() => {
        const M = r?.movimientos[mov]?.matrices[paso];
        if (!r || !M) { onPose(null); return; }
        const f = M.flat();
        onPose(r.movil === antagonista ? f : invertirRigida(f));
    }, [r, mov, paso]); // eslint-disable-line react-hooks/exhaustive-deps
    useEffect(() => () => onPose(null), []); // eslint-disable-line react-hooks/exhaustive-deps

    const campo = (k: keyof Valores, etiqueta: string, id: string) => (
        <label className="flex items-center justify-between gap-1">
            <span className="text-muted text-[11px]">{etiqueta}</span>
            <input id={id} inputMode="decimal" value={v[k]} onChange={(e) => setV((x) => ({ ...x, [k]: e.target.value }))}
                   className="w-14 h-6 rounded-md bg-surface border border-line px-1 text-right tabular-nums" />
        </label>
    );

    const simular = async () => {
        setError(null); setSimulando(true); setR(null); onResultado(null);
        const lado = (g: string, b: string, i: string) => ({ guia_grados: num(g), bennett_grados: num(b), desplazamiento_inmediato_mm: num(i || '0') });
        const res = await pedir<Articulador>('articulador', {
            malla, antagonista, fdi,
            ...montajeYRecorridos(v),
            condilos: { izquierdo: lado(v.guiaI, v.bennettI, v.issI), derecho: lado(v.guiaD, v.bennettD, v.issD), fuente: v.fuenteCondilos },
            paso_mm: 0.25, restauracion: { posiciones: Array.from(posiciones) },
        });
        setSimulando(false);
        if (!res.ok) { setError(res.error); return; }
        if (!res.resultado.movimientos) { setError(res.resultado.avisos.join(' ')); return; }
        setR(res.resultado); setPaso(0); onResultado(res.resultado);
    };

    const actual = r?.movimientos[mov];
    const p = actual?.pasos[paso];
    const listo = !!(v.guiaI && v.guiaD && v.bennettI && v.bennettD && v.fuenteCondilos.trim() && v.fuenteMontaje.trim());
    return (
        <div id="articulador" className="pt-2 mt-1 border-t border-line space-y-1.5">
            <div className="font-bold">Articulador virtual</div>
            <div className="text-[11px] text-faint">La mandíbula se mueve con estos valores y cierra hasta que los dientes del paciente tocan; la pieza no guía: si se mete en el antagonista en el recorrido, es interferencia.</div>
            <div className="grid grid-cols-2 gap-x-2 gap-y-1">
                {campo('bonwill', 'Bonwill (mm)', 'art-bonwill')}
                {campo('balkwill', 'Balkwill (°)', 'art-balkwill')}
            </div>
            <input id="art-fuente-montaje" value={v.fuenteMontaje} onChange={(e) => setV((x) => ({ ...x, fuenteMontaje: e.target.value }))}
                   placeholder="Fuente del montaje" className="w-full h-7 rounded-md bg-surface border border-line px-1.5 text-[11px]" />
            <div className="grid grid-cols-[auto_1fr_1fr] gap-x-2 gap-y-1 items-center text-[11px]">
                <span /><span className="text-muted text-center">Izq.</span><span className="text-muted text-center">Der.</span>
                {([['Guía condílea (°)', 'guiaI', 'guiaD'], ['Bennett (°)', 'bennettI', 'bennettD'], ['Desplaz. inmediato (mm)', 'issI', 'issD']] as const).map(([et, a, b]) => (
                    <div key={et} className="contents">
                        <span className="text-muted">{et}</span>
                        {[a, b].map((k) => (
                            <input key={k} id={`art-${k}`} inputMode="decimal" value={v[k]} onChange={(e) => setV((x) => ({ ...x, [k]: e.target.value }))}
                                   className="h-6 rounded-md bg-surface border border-line px-1 text-right tabular-nums" />
                        ))}
                    </div>
                ))}
            </div>
            <input id="art-fuente-condilos" value={v.fuenteCondilos} onChange={(e) => setV((x) => ({ ...x, fuenteCondilos: e.target.value }))}
                   placeholder="Fuente: registro del paciente, arco facial o el articulador del laboratorio"
                   className="w-full h-7 rounded-md bg-surface border border-line px-1.5 text-[11px]" />
            <div className="text-[11px] text-faint">La guía condílea se toma respecto del plano oclusal (sin arco facial no hay plano de Frankfort). Bennett y desplazamiento inmediato son los del cóndilo de balanceo.</div>
            <div className="grid grid-cols-2 gap-x-2 gap-y-1">
                {campo('protrusion', 'Prot.', 'art-rec-protrusion')}
                {campo('retrusion', 'Retr.', 'art-rec-retrusion')}
                {campo('latI', 'Lat. izq.', 'art-rec-izq')}
                {campo('latD', 'Lat. der.', 'art-rec-der')}
            </div>
            <div className="text-[11px] text-faint">Recorrido simulado de cada movimiento, en mm (cuánto viaja el cóndilo). La retrusión es opcional: los dos cóndilos atrás, en horizontal y sin Bennett.</div>
            <div className="text-muted text-[11px] pt-1">Mesa incisal (opcional)</div>
            <div className="grid grid-cols-3 gap-x-2">
                {campo('mesaInc', 'Incl. (°)', 'art-mesa-inc')}
                {campo('mesaLatI', 'Lat. izq.', 'art-mesa-izq')}
                {campo('mesaLatD', 'Lat. der.', 'art-mesa-der')}
            </div>
            <input id="art-fuente-mesa" value={v.fuenteMesa} onChange={(e) => setV((x) => ({ ...x, fuenteMesa: e.target.value }))}
                   placeholder="Fuente de la mesa (sin mesa, guían los dientes)" className="w-full h-7 rounded-md bg-surface border border-line px-1.5 text-[11px]" />
            <select id="art-guia-mesa" value={v.guiaMesa} onChange={(e) => setV((x) => ({ ...x, guiaMesa: e.target.value as Valores['guiaMesa'] }))}
                    title="Con mesa: gana lo que más abre (mesa o dientes, como el articulador físico) o manda la mesa y los dientes del paciente sólo se miden"
                    className="w-full h-7 rounded-md bg-surface border border-line px-1 text-[11px]">
                <option value="la que mas abre">Con mesa: gana lo que más abre</option>
                <option value="mesa">Con mesa: manda la mesa (los dientes se miden)</option>
            </select>
            <button id="art-simular" onClick={() => void simular()} disabled={deshabilitado || simulando || !listo}
                    className="w-full h-7 rounded-md btn-primario font-semibold disabled:opacity-50">{simulando ? 'Simulando…' : 'Simular movimientos'}</button>
            {error && <div className="text-[11px] text-red-600">{error}</div>}
            {r && (
                <div id="art-resultado" className="space-y-1.5">
                    {MOV.filter(([k]) => r.movimientos[k]).map(([k, et]) => {
                        const x = r.movimientos[k];
                        const i = x.interferencia_mm ?? 0, tol = r.tolerancia_contacto_mm;
                        return (
                            <div key={k} className="flex justify-between text-[11px]">
                                <span className="text-muted">{et}</span>
                                <span className={i > tol ? 'text-red-600 font-semibold' : ''}>
                                    {i > tol ? `se mete ${mm(i)} a ${mm(x.interferencia_en_mm ?? 0)}` : 'sin interferencia'}
                                </span>
                            </div>
                        );
                    })}
                    {r.avisos.length > 0 && <div id="art-avisos" className="text-[11px] text-amber-700">{r.avisos.join(' ')}</div>}
                    <div className="flex gap-1">
                        {MOV.filter(([k]) => r.movimientos[k]).map(([k, et]) => (
                            <button key={k} id={`art-ver-${k}`} onClick={() => { setMov(k); setPaso(0); }}
                                    className={`flex-1 h-6 rounded-md border border-line text-[11px] font-semibold ${mov === k ? 'btn-primario' : 'bg-surface'}`}>{et}</button>
                        ))}
                    </div>
                    {actual && (
                        <>
                            <input id="art-paso" type="range" min={0} max={actual.pasos.length - 1} step={1} value={paso}
                                   onChange={(e) => setPaso(Number(e.target.value))} className="w-full" />
                            {p && (
                                <div id="art-paso-texto" className="text-[11px] text-muted">
                                    {mm(p.s_mm)} de recorrido · el frente abre {mm(p.apertura_incisal_mm)} · contactos: {p.contactos_izquierda} izq., {p.contactos_derecha} der.
                                    {actual.lado_de_trabajo && ` (trabaja la ${actual.lado_de_trabajo})`}
                                </div>
                            )}
                        </>
                    )}
                    <div className="text-[11px] text-faint">«Movimientos» en Inspección pinta la holgura mínima de la pieza en todo el recorrido.</div>
                </div>
            )}
        </div>
    );
}

/** La inversa de una rígida 4×4 (en filas): Rᵀ y −Rᵀt. */
function invertirRigida(m: number[]): number[] {
    const R = [[m[0], m[1], m[2]], [m[4], m[5], m[6]], [m[8], m[9], m[10]]];
    const t = [m[3], m[7], m[11]];
    const o: number[] = [];
    for (let i = 0; i < 3; i++) {
        const fila = [R[0][i], R[1][i], R[2][i]];
        o.push(...fila, -(fila[0] * t[0] + fila[1] * t[1] + fila[2] * t[2]));
    }
    return [...o, 0, 0, 0, 1];
}
