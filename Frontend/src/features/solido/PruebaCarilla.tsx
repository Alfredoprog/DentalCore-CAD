/**
 * PRUEBA DE PUNTA A PUNTA DE LA CARILLA (herramienta interna, `?pantalla=prueba-carilla`).
 *
 * La cadena de «Sólido» con `tipo: carilla`, sin clics, sobre un caso del banco de carillas (`Motor/carilla_virtual.py`,
 * en `~/Desktop/datasets/banco_preparaciones/carillas`; el `verdad.json` copiado en `public/_banco/carillas/`):
 *   1. el Motor abre la arcada tallada (ventana vestibular), el antagonista y la pieza;
 *   2. el margen de Apex con 8 anclajes del margen verdadero, validado (`fijar_margen`);
 *   3. la pieza: «original» = el diente sin tallar (aísla la cáscara, como `carilla_banco.rs`); «corona» = la corona del
 *      Motor colocada sobre ese margen y ajustada en «Oclusión», que es lo que hoy haría la pantalla;
 *   4. la cáscara de carilla en WebAssembly (`generar_carilla`: eje propuesto, recortada en el margen);
 *   5. el Motor la mide (`medir_solido` con `tipo: carilla`) y, aparte, contra la carilla ideal del banco.
 */
import React, { useState } from 'react';
import { archivoDelMotor, pedir } from '../../motor';
import type { Corona, MallaAbierta, Margen, Oclusion, SolidoMedido } from '../../motor';
import { geometria } from '../../geometria/geometria';

const BANCO = '~/Desktop/datasets/banco_preparaciones/carillas';
const DISTANCIAS = { antagonista_mm: 0, vecino_mm: 0, entrada_vecino_mm: 0.05, fuente: 'arnés del banco: contacto justo, NO clínico (prueba interna)' };
// cotas del arnés, NO clínicas: el espesor mínimo de una carilla cerámica ronda 0,3–0,5 mm (lo declara el material)
const COTAS = { espaciador_mm: 0.045, margen_mm: 0.02, rampa_mm: 1.0, espesor_mm: 0.3, fuente: 'valores del arnés de medición, no clínicos (prueba interna)' };

type Paso = { titulo: string; ok: boolean; detalle: string };
const um = (x?: number) => `${(1000 * (x ?? 0)).toFixed(0)} µm`;

export const PruebaCarilla: React.FC = () => {
    const [caso, setCaso] = useState('001_11');
    const [pieza, setPieza] = useState<'original' | 'corona'>('original');
    const [pasos, setPasos] = useState<Paso[]>([]);
    const [corriendo, setCorriendo] = useState(false);

    const correr = async () => {
        setCorriendo(true);
        const log: Paso[] = [];
        const anota = (p: Paso) => { log.push(p); setPasos([...log]); return p.ok; };
        try {
            const fdi = Number(caso.split('_')[1]);
            const ra = await pedir<MallaAbierta>('abrir_malla', { ruta: `${BANCO}/${caso}/arcada_superior_preparada.stl` });
            if (!anota({ titulo: '1. Abrir la arcada tallada', ok: ra.ok && !!ra.resultado.stl, detalle: ra.ok ? `${ra.resultado.triangulos} triángulos` : ra.error })) return;
            const arc = (ra as { ok: true; resultado: MallaAbierta }).resultado;
            const rn = await pedir<MallaAbierta>('abrir_malla', { ruta: `${BANCO}/${caso}/antagonista.stl` });
            if (!anota({ titulo: '   y el antagonista', ok: rn.ok, detalle: rn.ok ? rn.resultado.malla : rn.error })) return;
            const ant = (rn as { ok: true; resultado: MallaAbierta }).resultado;

            const rs = await geometria();
            const ctl = new rs.ControladorMargen(new Uint8Array(await (await fetch(archivoDelMotor(arc.stl!))).arrayBuffer()));
            const verdad = (await (await fetch(`/_banco/carillas/${caso}/verdad.json`)).json()) as { margen_mm: number[][]; eje_insercion: number[] };
            const m = verdad.margen_mm;
            for (let k = 0; k < 8; k++) { const p = m[Math.floor((k * m.length) / 8)]; ctl.agregar(p[0], p[1], p[2], true, false); }
            const ternas = (a: Float32Array) => Array.from({ length: a.length / 3 }, (_, i) => [a[3 * i], a[3 * i + 1], a[3 * i + 2]]);
            const rf = await pedir<Margen>('fijar_margen', { malla: arc.malla, puntos: ternas(ctl.curva()), anclajes: ternas(ctl.nodos()) });
            if (!anota({ titulo: '2. Margen de Apex alrededor de la ventana (8 anclajes del verdadero), validado', ok: rf.ok && rf.resultado.aprueba,
                detalle: rf.ok ? `se despega ${um(rf.resultado.separacion?.max_mm)} · ${rf.resultado.largo_mm?.toFixed(1)} mm · ${rf.resultado.avisos.join(' ')}` : rf.error })) return;

            let piezaStl: string;
            if (pieza === 'original') {
                const rp = await pedir<MallaAbierta>('abrir_malla', { ruta: `${BANCO}/${caso}/diente_original.stl` });
                if (!anota({ titulo: '3. La pieza: el diente sin tallar', ok: rp.ok && !!rp.resultado.stl, detalle: rp.ok ? `${rp.resultado.triangulos} triángulos` : rp.error })) return;
                piezaStl = (rp as { ok: true; resultado: MallaAbierta }).resultado.stl!;
            } else {
                // el giro: el que propone el contorno de la arcada, confirmado (lo que haría la persona mirándola); con 0 fijo un
            // central superior quedaba girado 90° (012_21)
            const r0 = await pedir<Corona>('corona', { malla: arc.malla, antagonista: ant.malla, fdi, cascara: 'apex' });
            const giro = r0.ok ? r0.resultado.giro_propuesto_grados ?? 0 : 0;
            const rc = await pedir<Corona>('corona', { malla: arc.malla, antagonista: ant.malla, fdi, giro_grados: giro, cascara: 'apex' });
                if (!anota({ titulo: `3. La pieza: corona ${fdi} del Motor colocada sobre el margen de la ventana`, ok: rc.ok && !!rc.resultado.stl,
                    detalle: rc.ok ? `escala ×${rc.resultado.escala?.toFixed(2)} · ${rc.resultado.avisos.join(' ')}` : rc.error })) return;
                const ro = await pedir<Oclusion>('oclusion', { malla: arc.malla, ...DISTANCIAS });
                const oc = ro.ok ? ro.resultado : null;
                if (!anota({ titulo: '   y ajustada en «Oclusión»', ok: !!oc?.stl, detalle: oc ? `${oc.avisos.length} avisos ${oc.avisos.join(' ')}` : (ro as { ok: false; error: string }).error })) return;
                piezaStl = oc!.stl!;
            }

            let s;
            try {
                s = rs.generar_carilla(ctl, new Uint8Array(await (await fetch(archivoDelMotor(piezaStl))).arrayBuffer()),
                    COTAS.espaciador_mm, COTAS.margen_mm, COTAS.rampa_mm, COTAS.espesor_mm, COTAS.fuente, new Float32Array());
            } catch (e) {
                anota({ titulo: '4. Cáscara de carilla', ok: false, detalle: (e as Error).message });
                return;
            }
            const ej = s.eje, ev = verdad.eje_insercion;
            const ang = (180 / Math.PI) * Math.acos(Math.min(1, ej[0] * ev[0] + ej[1] * ev[1] + ej[2] * ev[2]));
            anota({ titulo: '4. Cáscara de carilla (WebAssembly), recortada en el margen', ok: true,
                detalle: `${s.indices.length / 3} triángulos · eje propuesto a ${ang.toFixed(1)}° del verdadero ${s.aviso}` });
            const rm = await pedir<SolidoMedido>('medir_solido', {
                malla: arc.malla, posiciones: Array.from(s.posiciones), indices: Array.from(s.indices), oclusal: Array.from(s.eje), tipo: 'carilla',
                espaciador_mm: COTAS.espaciador_mm, rampa_mm: COTAS.rampa_mm, fuente: COTAS.fuente,
                externos: Array.from(s.externos), espesor_minimo_mm: COTAS.espesor_mm,
                auditoria: { valida_para_produccion: s.valida, aviso: s.aviso },
            });
            const g = rm.ok ? rm.resultado : null;
            anota({ titulo: '5. Medida por el Motor (tipo carilla)', ok: !!g?.aprueba,
                detalle: g ? `cemento real ${um(g.cemento?.mediana_mm)} (declarado ${COTAS.espaciador_mm * 1000}) en ${g.cemento?.puntos} puntos · penetración ${(g.penetracion_pct ?? 0).toFixed(2)} % · estanca ${g.estanca ? 'sí' : 'no'} · cierre ${um(g.cierre_margen?.max_mm)} · espesor mín ${um(g.espesor?.min_mm)} (${g.espesor?.bajo_minimo ?? '?'} bajo ${COTAS.espesor_mm * 1000}) · antagonista ${um(g.antagonista?.penetracion_max_mm)} · volumen ${g.volumen_mm3?.toFixed(1)} mm³ · ${g.avisos.join(' ')}`
                    : (rm as { ok: false; error: string }).error });
            if (g?.aprueba && pieza === 'original') {
                const s2 = s.reforzar_espesor(0);
                const r2 = await pedir<SolidoMedido>('medir_solido', {
                    malla: arc.malla, posiciones: Array.from(s2.posiciones), indices: Array.from(s2.indices), oclusal: Array.from(s.eje), tipo: 'carilla',
                    espaciador_mm: COTAS.espaciador_mm, rampa_mm: COTAS.rampa_mm, fuente: COTAS.fuente, externos: Array.from(s2.externos), espesor_minimo_mm: COTAS.espesor_mm,
                });
                const h = r2.ok ? r2.resultado : null;
                anota({ titulo: '6. «Reforzar espesor» sobre la carilla no toca el intradós', ok: !!h?.aprueba && Math.abs((h.cemento?.mediana_mm ?? 0) - (g.cemento?.mediana_mm ?? 0)) <= 0.002,
                    detalle: h ? `cemento ${um(h.cemento?.mediana_mm)} · espesor mín ${um(h.espesor?.min_mm)} · estanca ${h.estanca ? 'sí' : 'no'}` : (r2 as { ok: false; error: string }).error });
                s2.free();
                // 7. POR ZONA: con +0,3 en el tercio incisal (por el eje largo que da la arcada, `oclusal_de_la_arcada`) la
                // carilla queda corta en el incisal; «Reforzar espesor» por ESE eje la lleva al objetivo y el Motor la
                // aprueba. Contraprueba: reforzando sin el eje (sólo el mínimo general) el incisal sigue corto
                const INC = 0.3;
                const medir = (x: typeof s) => pedir<SolidoMedido>('medir_solido', {
                    malla: arc.malla, posiciones: Array.from(x.posiciones), indices: Array.from(x.indices), oclusal: Array.from(s.eje), tipo: 'carilla',
                    espaciador_mm: COTAS.espaciador_mm, rampa_mm: COTAS.rampa_mm, fuente: COTAS.fuente, externos: Array.from(x.externos),
                    espesor_minimo_mm: COTAS.espesor_mm, espesor_incremento_oclusal_mm: INC });
                const z0 = await medir(s);
                const el = z0.ok ? z0.resultado.espesor?.eje_largo?.eje : undefined;
                const antes = z0.ok ? z0.resultado.espesor?.oclusal?.bajo_minimo ?? -1 : -1;
                if (el?.length === 3) {
                    const se = s.reforzar_espesor_eje(INC, el[0], el[1], el[2]);
                    const sg = s.reforzar_espesor(0);
                    const ze = await medir(se), zg = await medir(sg);
                    const oe = ze.ok ? ze.resultado.espesor?.oclusal : undefined, og = zg.ok ? zg.resultado.espesor?.oclusal : undefined;
                    anota({ titulo: `7. Por zona (+${INC * 1000} µm incisal, eje largo de ${z0.ok ? z0.resultado.espesor?.eje_largo?.origen : '?'}): reforzar por el eje largo llena el incisal`,
                        ok: antes > 0 && oe?.bajo_minimo === 0 && (og?.bajo_minimo ?? 0) > 0 && !!ze.ok && !!ze.resultado.estanca,
                        detalle: `incisal bajo el mínimo: ${antes} antes · ${oe?.bajo_minimo} reforzando por el eje (mín ${um(oe?.min_mm)} contra ${um(oe?.minimo_mm)}) · ${og?.bajo_minimo} reforzando sin el eje (contraprueba) · ${ze.ok ? ze.resultado.avisos.join(' ') : ''}` });
                    se.free(); sg.free();
                } else {
                    anota({ titulo: '7. Por zona: sin eje largo', ok: false, detalle: z0.ok ? z0.resultado.avisos.join(' ') : (z0 as { ok: false; error: string }).error });
                }
            }
            s.free();
        } finally {
            setCorriendo(false);
        }
    };

    return (
        <div className="fixed inset-0 bg-app text-body p-6 overflow-auto">
            <h1 className="text-lg font-black">Prueba de la carilla, de punta a punta</h1>
            <p className="text-[13px] text-muted mt-1">Herramienta interna. Caso del banco de carillas con el margen verdadero; cotas del arnés, no clínicas.</p>
            <div className="mt-4 flex items-center gap-2">
                <input id="caso-carilla" value={caso} onChange={(e) => setCaso(e.target.value)} className="h-8 w-24 rounded-md bg-surface border border-line px-2 text-[13px]" />
                <select id="pieza-carilla" value={pieza} onChange={(e) => setPieza(e.target.value as 'original' | 'corona')} className="h-8 rounded-md bg-surface border border-line px-2 text-[13px]">
                    <option value="original">pieza: el diente sin tallar</option>
                    <option value="corona">pieza: corona del Motor</option>
                </select>
                <button onClick={() => void correr()} disabled={corriendo} className="h-8 px-3 rounded-md bg-primary text-white text-[13px] font-bold disabled:opacity-50">
                    {corriendo ? 'Corriendo…' : 'Correr'}
                </button>
            </div>
            <ol className="mt-4 space-y-2 max-w-3xl">
                {pasos.map((p, i) => (
                    <li key={i} className="rounded-lg border border-line bg-surface px-3 py-2 text-[13px]">
                        <b className={p.ok ? 'text-ok' : 'text-riesgo'}>{p.ok ? '✓' : '✗'} {p.titulo}</b>
                        <div className="text-muted mt-0.5">{p.detalle}</div>
                    </li>
                ))}
            </ol>
        </div>
    );
};
