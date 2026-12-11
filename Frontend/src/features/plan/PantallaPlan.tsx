/**
 * EL PLAN DE VARIAS PIEZAS (fase 6 de docs/general-apex.md): qué se hace en cada diente y cuáles van unidos.
 *
 * El odontograma es el de Apex DentalCraft (`ui/odontogram.rs`, GPL-3.0): las dos arcadas FDI sobre un óvalo con los
 * pesos angulares de cada pieza (`ANGULAR_WEIGHTS`, `compute_arch_angles`), un círculo conector entre cada par de
 * vecinos del lado de adentro, clic para elegir y Mayús+clic para elegir el tramo. Lo que se marca lo valida el Motor
 * (`plan_unidades`): la pantalla dibuja lo que vuelve, con sus avisos tal cual, y no decide si un puente sirve.
 */
import { useEffect, useMemo, useState } from 'react';
import { geometria } from '../../geometria/geometria';
import { pedir, type PlanUnidades, type UnidadPlan } from '../../motor';
import { MATERIALES_FABRICANTE } from '../solido/materialesFabricante';

const SUPERIOR = [18, 17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27, 28];
const INFERIOR = [48, 47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37, 38];
// Apex, `ANGULAR_WEIGHTS`: cuánto arco ocupa cada pieza, de distal derecho a distal izquierdo
const PESOS = [1.0, 1.12, 1.22, 0.92, 0.9, 0.92, 0.82, 0.95, 0.95, 0.82, 0.92, 0.9, 0.92, 1.22, 1.12, 1.0];
const VITA = ['A1', 'A2', 'A3', 'A3.5', 'A4', 'B1', 'B2', 'B3', 'BL1', 'BL2', 'BL3', 'C1', 'C2', 'D2', 'D3'];
const TIPOS: [UnidadPlan['tipo'], string][] = [['corona', 'Corona'], ['pilar', 'Pilar'], ['pontico', 'Póntico'],
    ['carilla', 'Carilla'], ['incrustacion', 'Incrustación'], ['cofia', 'Cofia']];
const RELLENO: Record<UnidadPlan['tipo'], string> = { corona: '#f2d27a', pilar: '#7fb3ff', pontico: '#c9a3ff',
    carilla: '#9ee6c4', incrustacion: '#ffb38a', cofia: '#d0d0d0' };

/** Apex, `compute_arch_angles`: el ángulo del centro de cada pieza, repartiendo el arco según su peso. */
function angulos(desde: number, hasta: number) {
    const total = PESOS.reduce((a, b) => a + b, 0);
    let acc = 0;
    return PESOS.map((w) => { const f = (acc + w / 2) / total; acc += w; return ((desde + f * (hasta - desde)) * Math.PI) / 180; });
}

// la geometría del óvalo de Apex sobre un lienzo fijo
const W = 380, H = 520, CX = W / 2, MID = H / 2, GAP = 14, RY = 200, RX = 128;
const POS: Record<number, { x: number; y: number; nx: number; ny: number }> = {};
for (const [arcada, ang, cy] of [[SUPERIOR, angulos(183, 357), MID - GAP], [INFERIOR, angulos(177, 3), MID + GAP]] as const) {
    arcada.forEach((f, i) => {
        const t = ang[i];
        let nx = Math.cos(t) / RX, ny = Math.sin(t) / RY;
        const l = Math.hypot(nx, ny);
        nx /= l; ny /= l;
        POS[f] = { x: CX + RX * Math.cos(t), y: cy + RY * Math.sin(t), nx, ny };
    });
}
const radio = (f: number) => ({ 1: 9, 2: 8.5, 3: 9.5, 4: 10, 5: 10, 6: 12.5, 7: 12, 8: 11 } as Record<number, number>)[f % 10];
// Apex: el conector va en el punto medio de los dos vecinos, 12,2 hacia adentro por la normal media
const PARES = [SUPERIOR, INFERIOR].flatMap((a) => a.slice(0, -1).map((f, i) => [f, a[i + 1]] as const));

type Material = NonNullable<UnidadPlan['material']>;

export function PantallaPlan() {
    const [plan, setPlan] = useState<PlanUnidades>({ aprueba: true, avisos: [], unidades: [], puentes: [] });
    const [error, setError] = useState('');
    const [sel, setSel] = useState<number[]>([]);
    const [ancla, setAncla] = useState<number | null>(null);
    const [tipo, setTipo] = useState<UnidadPlan['tipo']>('corona');
    const [materiales, setMateriales] = useState<string[]>([]);
    const [material, setMaterial] = useState<Material>({ nombre: '', fuente: '' });
    const porFdi = useMemo(() => Object.fromEntries(plan.unidades.map((u) => [u.fdi, u])), [plan]);

    useEffect(() => { void geometria().then((rs) => setMateriales(JSON.parse(rs.materiales_apex()).map((m: { nombre: string }) => m.nombre))); }, []);

    async function validar(unidades: UnidadPlan[], unir?: { a: number; b: number; unir: boolean }) {
        const r = await pedir<PlanUnidades>('plan_unidades', { unidades, ...(unir ? { unir } : {}) });
        if (r.ok) { setPlan(r.resultado); setError(''); } else setError(r.error);
    }

    function clic(f: number, mayus: boolean) {
        // Apex, `toggle_tooth_click`: con Mayús elige el tramo desde el ancla, en la misma arcada
        if (mayus && ancla !== null) {
            for (const a of [SUPERIOR, INFERIOR]) {
                const i = a.indexOf(ancla), j = a.indexOf(f);
                if (i >= 0 && j >= 0) {
                    setSel((s) => [...new Set([...s, ...a.slice(Math.min(i, j), Math.max(i, j) + 1)])]);
                    setAncla(f);
                    return;
                }
            }
        }
        setSel((s) => (s.includes(f) ? s.filter((x) => x !== f) : [...s, f]));
        setAncla(f);
    }

    const conAplicado = (cambio: (u: UnidadPlan) => UnidadPlan, agregar: boolean) => {
        const nuevas = plan.unidades.map((u) => (sel.includes(u.fdi) ? cambio(u) : u));
        if (agregar) for (const f of sel) if (!porFdi[f]) nuevas.push(cambio({ fdi: f, tipo, material: null, color: null, conectado_a: [] }));
        return nuevas;
    };
    // quitar una pieza también la saca de las uniones de sus vecinos (si no, el Motor avisa que está unida a algo que no está)
    const quitar = () => validar(plan.unidades.filter((u) => !sel.includes(u.fdi))
        .map((u) => ({ ...u, conectado_a: u.conectado_a.filter((c) => !sel.includes(c)) })));

    return (
        <div className="h-screen flex bg-app text-ink text-[13px]">
            <svg width={W} height={H} className="m-4 shrink-0 select-none">
                <line x1={CX} y1={20} x2={CX} y2={H - 20} stroke="currentColor" opacity={0.15} />
                <line x1={CX - RX * 0.68} y1={MID} x2={CX + RX * 0.68} y2={MID} stroke="currentColor" opacity={0.15} />
                {[...SUPERIOR, ...INFERIOR].map((f) => {
                    const p = POS[f], u = porFdi[f], r = radio(f), elegido = sel.includes(f);
                    return (
                        <g key={f} data-fdi={f} onClick={(e) => clic(f, e.shiftKey)} className="cursor-pointer">
                            <circle cx={p.x} cy={p.y} r={r} fill={u ? RELLENO[u.tipo] : 'transparent'}
                                    stroke={elegido ? '#2f7cf6' : 'currentColor'} strokeWidth={elegido ? 2.5 : 1}
                                    strokeDasharray={u?.tipo === 'pontico' ? '3 2' : undefined} opacity={u || elegido ? 1 : 0.5} />
                            <text x={p.x + p.nx * (r + 9)} y={p.y + p.ny * (r + 9) + 3.5} textAnchor="middle" fontSize={10}
                                  fill="currentColor" opacity={0.75}>{f}</text>
                        </g>
                    );
                })}
                {PARES.map(([a, b]) => {
                    const p = POS[a], q = POS[b];
                    let nx = p.nx + q.nx, ny = p.ny + q.ny;
                    const l = Math.hypot(nx, ny); nx /= l; ny /= l;
                    const x = (p.x + q.x) / 2 - nx * 12.2 * 1.6, y = (p.y + q.y) / 2 - ny * 12.2 * 1.6;
                    const unidos = !!porFdi[a]?.conectado_a.includes(b);
                    const ambos = !!(porFdi[a] && porFdi[b]);
                    return (
                        <circle key={`${a}-${b}`} data-conector={`${a}-${b}`} cx={x} cy={y} r={unidos || ambos ? 6.8 : 4.4}
                                fill={unidos ? '#2f7cf6' : 'transparent'} stroke="currentColor" strokeWidth={1}
                                opacity={unidos || ambos ? 1 : 0.35} className="cursor-pointer"
                                onClick={() => void validar(plan.unidades, { a, b, unir: !unidos })}>
                            <title>{unidos ? `Separar ${a} y ${b}` : `Unir ${a} y ${b}`}</title>
                        </circle>
                    );
                })}
            </svg>

            <div className="flex-1 p-4 space-y-3 overflow-auto max-w-[520px]">
                <div className="font-bold text-[15px]">Plan del caso</div>
                <div className="text-muted">Clic elige un diente, Mayús+clic el tramo. El círculo entre dos vecinos los une o los separa.</div>
                <div className="p-3 rounded-lg bg-surface border border-line space-y-2">
                    <div className="font-semibold">Elegidos: {sel.length ? sel.join(', ') : '—'}</div>
                    <div className="flex gap-1.5 items-center">
                        <select id="plan-tipo" value={tipo} onChange={(e) => setTipo(e.target.value as UnidadPlan['tipo'])}
                                className="h-7 rounded-md bg-app border border-line px-1">
                            {TIPOS.map(([k, et]) => <option key={k} value={k}>{et}</option>)}
                        </select>
                        <button id="plan-poner" disabled={!sel.length} onClick={() => void validar(conAplicado((u) => ({ ...u, tipo }), true))}
                                className="h-7 px-2 rounded-md bg-acento text-white font-bold disabled:opacity-50">Poner</button>
                        <button disabled={!sel.length} onClick={() => void quitar()}
                                className="h-7 px-2 rounded-md border border-line disabled:opacity-50">Quitar</button>
                        <button disabled={!sel.length} onClick={() => setSel([])} className="h-7 px-2 rounded-md border border-line disabled:opacity-50">Limpiar</button>
                    </div>
                    <div className="flex gap-1.5 items-center">
                        <span className="text-muted w-16">Color</span>
                        <select id="plan-color" value="" disabled={!sel.length}
                                onChange={(e) => void validar(conAplicado((u) => ({ ...u, color: e.target.value || null }), false))}
                                className="h-7 rounded-md bg-app border border-line px-1">
                            <option value="">VITA…</option>
                            {VITA.map((c) => <option key={c}>{c}</option>)}
                        </select>
                    </div>
                    <div className="space-y-1">
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted w-16">Fabricante</span>
                            <select id="plan-fabricante" value="" onChange={(e) => {
                                const m = MATERIALES_FABRICANTE[Number(e.target.value)];
                                if (m) setMaterial({ nombre: m.nombre, fuente: m.puente?.fuente ?? m.corona?.posterior.fuente ?? '', puente: m.puente });
                            }} className="flex-1 h-7 rounded-md bg-app border border-line px-1">
                                <option value="">con sus límites de puente…</option>
                                {MATERIALES_FABRICANTE.map((m, i) => <option key={m.nombre} value={i}>{m.nombre}</option>)}
                            </select>
                        </div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted w-16">Material</span>
                            <input id="plan-material" list="plan-materiales" value={material.nombre} placeholder="nombre"
                                   onChange={(e) => setMaterial((m) => ({ nombre: e.target.value, fuente: m.fuente }))}
                                   className="flex-1 h-7 rounded-md bg-app border border-line px-1.5" />
                            <datalist id="plan-materiales">{materiales.map((m) => <option key={m} value={m} />)}</datalist>
                        </div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted w-16">Fuente</span>
                            <input id="plan-fuente" value={material.fuente} placeholder="IFU del fabricante o literatura"
                                   onChange={(e) => setMaterial((m) => ({ ...m, fuente: e.target.value }))}
                                   className="flex-1 h-7 rounded-md bg-app border border-line px-1.5" />
                            <button id="plan-poner-material" disabled={!sel.length || !material.nombre.trim()}
                                    onClick={() => void validar(conAplicado((u) => ({ ...u, material: { ...material } }), false))}
                                    className="h-7 px-2 rounded-md border border-line disabled:opacity-50">Aplicar</button>
                        </div>
                    </div>
                </div>

                {error && <div className="p-2 rounded-md border border-red-500 text-red-500">{error}</div>}
                <div id="plan-estado" className={`p-2 rounded-md border ${plan.aprueba ? 'border-green-600' : 'border-amber-500'}`}>
                    <div className="font-semibold">{plan.unidades.length === 0 ? 'Sin piezas en el plan' : plan.aprueba ? 'El plan aprueba' : 'El plan tiene avisos'}</div>
                    {plan.avisos.map((a) => <div key={a} className="text-[12px] mt-1">· {a}</div>)}
                </div>
                {plan.puentes.length > 0 && (
                    <div><div className="font-semibold">Puentes</div>
                        {plan.puentes.map((p) => <div key={p.join('-')} className="tabular-nums">{p.join(' – ')}</div>)}</div>
                )}
                {plan.unidades.length > 0 && (
                    <table className="w-full text-[12px]">
                        <thead><tr className="text-muted text-left"><th>Pieza</th><th>Trabajo</th><th>Material</th><th>Color</th><th>Unida a</th></tr></thead>
                        <tbody>{plan.unidades.map((u) => (
                            <tr key={u.fdi} className="border-t border-line">
                                <td className="tabular-nums">{u.fdi}</td><td>{TIPOS.find(([k]) => k === u.tipo)?.[1]}</td>
                                <td title={u.material?.fuente || 'sin fuente'}>{u.material?.nombre ?? '—'}</td>
                                <td>{u.color ?? '—'}</td><td className="tabular-nums">{u.conectado_a.join(', ') || '—'}</td>
                            </tr>))}</tbody>
                    </table>
                )}
            </div>
        </div>
    );
}
