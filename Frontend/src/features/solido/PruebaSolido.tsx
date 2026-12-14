/**
 * PRUEBA DE PUNTA A PUNTA DEL SÓLIDO (herramienta interna, `?pantalla=prueba-solido`). Fase 2 de docs/general-apex.md.
 *
 * La misma cadena que el diseño, sin clics, sobre un caso del banco (`~/Desktop/datasets/banco_preparaciones`):
 *   1. el Motor abre la arcada preparada y el antagonista (`abrir_malla`), que dejan su STL de trabajo;
 *   2. el margen de Apex (`ControladorMargen`) con 8 anclajes tomados del margen verdadero, validado (`fijar_margen`);
 *   3. la corona del Motor (`corona`: nuestra colocación y adaptación), que deja su STL;
 *   4. la oclusión del Motor (`oclusion`: contacto justo con el antagonista y los vecinos), que deja su STL;
 *   5. la cáscara de Apex en WebAssembly (`generar_solido`) con las cotas del arnés, sobre la corona ajustada;
 *   6. el Motor la mide (`medir_solido`): cemento real, penetración, estanca, pared al margen.
 * Cada paso dice qué pasó; si uno se niega, la prueba para ahí con el motivo.
 */
import React, { useRef, useState } from 'react';
import { LienzoCAD } from '../diseno/LienzoCAD';
import type { Esculpidor } from '../../geometria/pkg/dentalcore_cad_geometria.js';
import { archivoDelMotor, pedir } from '../../motor';
import type { Corona, MallaAbierta, Margen, Oclusion, SolidoMedido } from '../../motor';
import { geometria } from '../../geometria/geometria';

const BANCO = '~/Desktop/datasets/banco_preparaciones/casos';
// Las cotas del ARNÉS (Motor/medir_banco.py: MATERIAL), declaradas como tales: NO son clínicas.
// Las distancias del arnés (Motor/medir_banco.py: OBJETIVOS): contacto justo; NO clínicas.
const DISTANCIAS = { antagonista_mm: 0, vecino_mm: 0, entrada_vecino_mm: 0.05, fuente: 'arnés del banco: contacto justo, NO clínico (prueba interna)' };
const COTAS = { espaciador_mm: 0.045, margen_mm: 0.02, rampa_mm: 1.0, espesor_mm: 0.6, fresa_mm: 0, fuente: 'valores del arnés de medición, no clínicos (prueba interna)' };

type Paso = { titulo: string; ok: boolean; detalle: string };

export const PruebaSolido: React.FC = () => {
    const [caso, setCaso] = useState('011_16');
    const [pasos, setPasos] = useState<Paso[]>([]);
    const [corriendo, setCorriendo] = useState(false);
    // Al final queda la cáscara reforzada en el lienzo, en modo «Agregar», para probar el GESTO de esculpir con el mouse.
    const [lienzo, setLienzo] = useState<{ url: string; vivo: { posiciones: Float32Array; indices: Uint32Array; version: number; colores?: Float32Array } } | null>(null);
    const esc = useRef<Esculpidor | null>(null);
    const [toques, setToques] = useState(0);

    const correr = async () => {
        setCorriendo(true);
        const log: Paso[] = [];
        const anota = (p: Paso) => { log.push(p); setPasos([...log]); return p.ok; };
        try {
            const fdi = Number(caso.split('_')[1]);
            const ra = await pedir<MallaAbierta>('abrir_malla', { ruta: `${BANCO}/${caso}/arcada_preparada.stl` });
            if (!anota({ titulo: '1. Abrir la arcada preparada', ok: ra.ok && !!ra.ok && !!ra.resultado.stl, detalle: ra.ok ? `${ra.resultado.triangulos} triángulos · ${ra.resultado.stl}` : ra.error })) return;
            const arc = (ra as { ok: true; resultado: MallaAbierta }).resultado;
            const rn = await pedir<MallaAbierta>('abrir_malla', { ruta: `${BANCO}/${caso}/antagonista.stl` });
            if (!anota({ titulo: '   y el antagonista', ok: rn.ok, detalle: rn.ok ? rn.resultado.malla : rn.error })) return;
            const ant = (rn as { ok: true; resultado: MallaAbierta }).resultado;

            const rs = await geometria();
            const bytes = new Uint8Array(await (await fetch(archivoDelMotor(arc.stl!))).arrayBuffer());
            const ctl = new rs.ControladorMargen(bytes);
            const verdad = (await (await fetch(`/_banco/${caso}/verdad.json`)).json()) as { margen_mm: number[][] };
            const m = verdad.margen_mm;
            for (let k = 0; k < 8; k++) { const p = m[Math.floor((k * m.length) / 8)]; ctl.agregar(p[0], p[1], p[2], true, false); }
            const ternas = (a: Float32Array) => Array.from({ length: a.length / 3 }, (_, i) => [a[3 * i], a[3 * i + 1], a[3 * i + 2]]);
            const rf = await pedir<Margen>('fijar_margen', { malla: arc.malla, puntos: ternas(ctl.curva()), anclajes: ternas(ctl.nodos()) });
            if (!anota({ titulo: '2. Margen de Apex (8 anclajes del verdadero), validado', ok: rf.ok && rf.resultado.aprueba,
                detalle: rf.ok ? `se despega ${(1000 * (rf.resultado.separacion?.max_mm ?? 0)).toFixed(1)} µm · ${rf.resultado.largo_mm?.toFixed(1)} mm · ${rf.resultado.avisos.join(' ')}` : rf.error })) return;

            // el giro: el que propone el contorno de la arcada, confirmado (lo que haría la persona mirándola); con 0 fijo un
            // central superior quedaba girado 90° (012_21)
            const r0 = await pedir<Corona>('corona', { malla: arc.malla, antagonista: ant.malla, fdi, cascara: 'apex' });
            const giro = r0.ok ? r0.resultado.giro_propuesto_grados ?? 0 : 0;
            const rc = await pedir<Corona>('corona', { malla: arc.malla, antagonista: ant.malla, fdi, giro_grados: giro, cascara: 'apex' });
            if (!anota({ titulo: `3. Corona ${fdi} (colocada y adaptada; el cierre lo mide «Sólido»)`, ok: rc.ok && !!rc.resultado.stl,
                detalle: rc.ok ? `escala ×${rc.resultado.escala?.toFixed(2)} · ajuste cervical ${(1000 * (rc.resultado.ajuste_cervical_mm ?? 0)).toFixed(0)} µm · ${rc.resultado.avisos.join(' ')}` : rc.error })) return;
            const cor = (rc as { ok: true; resultado: Corona }).resultado;

            const ro = await pedir<Oclusion>('oclusion', { malla: arc.malla, ...DISTANCIAS });
            const oc = ro.ok ? ro.resultado : null;
            const ant_ = oc?.medidas?.obstaculos.antagonista;
            if (!anota({ titulo: '4. Oclusión (contacto justo con antagonista y vecinos)', ok: !!oc?.stl,
                detalle: oc?.medidas ? `antagonista: se metía ${(1000 * -(ant_?.hueco_min_antes_mm ?? 0)).toFixed(0)} µm, queda ${(1000 * (ant_?.penetracion_max_mm ?? 0)).toFixed(0)} µm (contraprueba ${(1000 * (oc.contraprueba_antagonista?.penetracion_max_mm ?? 0)).toFixed(0)} µm) · vecinos ${oc.vecinos?.join(', ')} · ${oc.avisos.length} avisos`
                    : (ro.ok ? ro.resultado.avisos.join(' ') : ro.error) })) return;

            const cb = new Uint8Array(await (await fetch(archivoDelMotor(oc!.stl!))).arrayBuffer());
            let s;
            try {
                s = rs.generar_solido(ctl, cb, new Float32Array(cor.oclusal!), COTAS.espaciador_mm, COTAS.margen_mm, COTAS.rampa_mm, COTAS.espesor_mm, COTAS.fresa_mm, false, COTAS.fuente);
            } catch (e) {
                anota({ titulo: '5. Cáscara de Apex', ok: false, detalle: (e as Error).message });
                return;
            }
            anota({ titulo: '5. Cáscara de Apex (WebAssembly), sobre la corona ajustada', ok: true, detalle: `${s.indices.length / 3} triángulos · auditoría: ${s.valida ? 'apta' : 'NO apta'}${s.eje_corregido ? ' · corrigió el eje' : ''} ${s.aviso}` });
            const medirS = (x: typeof s) => pedir<SolidoMedido>('medir_solido', {
                malla: arc.malla, posiciones: Array.from(x.posiciones), indices: Array.from(x.indices), oclusal: cor.oclusal,
                espaciador_mm: COTAS.espaciador_mm, rampa_mm: COTAS.rampa_mm, fuente: COTAS.fuente,
                externos: Array.from(x.externos), espesor_minimo_mm: COTAS.espesor_mm,
                auditoria: { valida_para_produccion: x.valida, aviso: x.aviso, eje_corregido: x.eje_corregido },
            });
            const rm = await medirS(s);
            const g = rm.ok ? rm.resultado : null;
            anota({ titulo: '6. Medido por el Motor', ok: !!g?.aprueba,
                detalle: g ? `cemento real ${(1000 * (g.cemento?.mediana_mm ?? 0)).toFixed(0)} µm (declarado ${COTAS.espaciador_mm * 1000}) · penetración ${(g.penetracion_pct ?? 0).toFixed(2)} % · estanca ${g.estanca ? 'sí' : 'no'} · cierre al margen ${(1000 * (g.cierre_margen?.max_mm ?? 0)).toFixed(0)} µm · espesor mín ${(1000 * (g.espesor?.min_mm ?? 0)).toFixed(0)} µm (${g.espesor?.bajo_minimo ?? '?'} bajo ${COTAS.espesor_mm * 1000}) · antagonista ${(1000 * (g.antagonista?.penetracion_max_mm ?? 0)).toFixed(0)} µm · ${g.avisos.join(' ')}` : (rm as { ok: false; error: string }).error });

            // Las herramientas de Apex sobre la cáscara. CONTRAPRUEBA: ninguna toca el intradós, así que el cemento real
            // tiene que quedar igual (±2 µm de la medida); el espesor no puede bajar del mínimo.
            const s2 = s.suavizar(3);
            const s3 = s2.reforzar_espesor(0);
            // el suavizado no puede EMPEORAR el espesor; el refuerzo lo tiene que dejar sin puntos por debajo
            let antes = g?.espesor?.bajo_minimo ?? 0, exacto = 0;
            for (const [titulo, x, cero] of [['7. Suavizado anatómico (3 vueltas)', s2, false], ['8. Refuerzo del espesor', s3, true]] as const) {
                const r = await medirS(x);
                const h = r.ok ? r.resultado : null;
                const dc = Math.abs((h?.cemento?.mediana_mm ?? 0) - (g?.cemento?.mediana_mm ?? 0));
                const bajo = h?.espesor?.bajo_minimo ?? 1e9;
                anota({ titulo, ok: !!h && dc <= 0.002 && (cero ? bajo === 0 : bajo <= antes),
                    detalle: h ? `cemento ${(1000 * (h.cemento?.mediana_mm ?? 0)).toFixed(0)} µm (cambió ${(1000 * dc).toFixed(1)}) · espesor mín ${(1000 * (h.espesor?.min_mm ?? 0)).toFixed(0)} µm (${h.espesor?.bajo_minimo} bajo) · antagonista ${(1000 * (h.antagonista?.penetracion_max_mm ?? 0)).toFixed(0)} µm · estanca ${h.estanca ? 'sí' : 'no'} · rendijas ${h.rendijas ?? '?'}` : (r as { ok: false; error: string }).error });
                antes = bajo;
                exacto = h?.espesor?.min_mm ?? 0;   // el del reforzado (el último), contra el que se juzga el mapa
            }
            {
                // CONTRAPRUEBA del refuerzo: lo que ya tenía espesor de sobra (≥ mínimo + 0,3 mm) no se toca. Subiendo el
                // objetivo global engordaba toda la corona hasta ~1,5 mm (puente 013, 05/12) y el paso 8 igual pasaba.
                // Se mide cuánto se MOVIÓ cada vértice, no el mapa: el mapa tira el rayo por la normal, y la normal de un
                // vértice quieto cambia cuando se mueven sus vecinos.
                const m2 = rs.mapa_espesor(s2.posiciones, s2.indices), p2 = s2.posiciones, p3 = s3.posiciones;
                const d: number[] = [];
                s2.externos.forEach((e, i) => { if (e && m2[i] >= COTAS.espesor_mm + 0.3) d.push(Math.hypot(p3[3 * i] - p2[3 * i], p3[3 * i + 1] - p2[3 * i + 1], p3[3 * i + 2] - p2[3 * i + 2])); });
                d.sort((a, b) => a - b);
                const p95 = d[Math.floor(0.95 * d.length)] ?? NaN;
                anota({ titulo: '8b. El refuerzo no engorda lo que ya tenía espesor', ok: d.length > 0 && p95 <= 0.05,
                    detalle: `${d.length} vértices con ≥ ${(1000 * (COTAS.espesor_mm + 0.3)).toFixed(0)} µm: se movieron, mediana ${(1000 * d[Math.floor(d.length / 2)]).toFixed(0)} µm, p95 ${(1000 * p95).toFixed(0)} µm (tope 50)` });
            }
            let negativa = '';
            try { s.emergencia(0.1, '').free(); } catch (e) { negativa = (e as Error).message; }
            anota({ titulo: '9. Perfil de emergencia sin fuente se niega', ok: negativa.includes('Sin fuente'), detalle: negativa || 'NO se negó' });

            // EL ESCULPIDO, por código. Un toque de «agregar» en el punto más alto de la cara oclusal: lo externo sube, el
            // intradós no se mueve, y «deshacer» vuelve EXACTAMENTE a lo de antes.
            const e = new rs.Esculpidor(s3);
            const p0 = e.posiciones;
            const ext = s3.externos;
            const dir = cor.oclusal!;
            let k = -1, best = -Infinity;
            for (let i = 0; i < ext.length; i++) if (ext[i]) { const h = p0[3 * i] * dir[0] + p0[3 * i + 1] * dir[1] + p0[3 * i + 2] * dir[2]; if (h > best) { best = h; k = i; } }
            e.empezar_trazo();
            for (let n = 0; n < 5; n++) e.pincel(p0[3 * k], p0[3 * k + 1], p0[3 * k + 2], 0, 1.5, 0.05);
            const p1 = e.posiciones;
            let subio = 0, intraMov = 0;
            for (let i = 0; i < ext.length; i++) {
                const d = [p1[3 * i] - p0[3 * i], p1[3 * i + 1] - p0[3 * i + 1], p1[3 * i + 2] - p0[3 * i + 2]];
                const m = Math.hypot(d[0], d[1], d[2]);
                if (ext[i]) subio = Math.max(subio, m); else intraMov = Math.max(intraMov, m);
            }
            e.deshacer();
            const p2 = e.posiciones;
            let resto = 0;
            for (let i = 0; i < p0.length; i++) resto = Math.max(resto, Math.abs(p2[i] - p0[i]));
            anota({ titulo: '10. Esculpir: agregar en la cúspide y deshacer', ok: subio > 0.05 && intraMov === 0 && resto === 0,
                detalle: `5 toques de 50 µm: lo externo se movió hasta ${(1000 * subio).toFixed(0)} µm · el intradós ${(1000 * intraMov).toFixed(1)} µm · después de deshacer quedan ${(1000 * resto).toFixed(1)} µm de diferencia` });
            // MOVER LA ANATOMÍA: subir 0,5 mm a lo largo del eje. La cúspide sube ~0,5; el intradós no se mueve; el borde junto
            // al margen casi nada (el peso es 0 en el margen). Volver a 0 da EXACTAMENTE la de partida (valores absolutos).
            e.transformar(0, 0, 0.5, 0, 0, 0, 1, 1, 1);
            const p3 = e.posiciones;
            let cuspide = 0, intra2 = 0;
            for (let i = 0; i < ext.length; i++) {
                const m = Math.hypot(p3[3 * i] - p0[3 * i], p3[3 * i + 1] - p0[3 * i + 1], p3[3 * i + 2] - p0[3 * i + 2]);
                if (!ext[i]) intra2 = Math.max(intra2, m);
            }
            cuspide = Math.hypot(p3[3 * k] - p0[3 * k], p3[3 * k + 1] - p0[3 * k + 1], p3[3 * k + 2] - p0[3 * k + 2]);
            const curva = ternas(ctl.curva());
            let borde = 0, nBorde = 0;
            for (let i = 0; i < ext.length; i++) {
                if (!ext[i]) continue;
                const q = [p0[3 * i], p0[3 * i + 1], p0[3 * i + 2]];
                const dm = Math.min(...curva.map((c) => Math.hypot(c[0] - q[0], c[1] - q[1], c[2] - q[2])));
                if (dm < 0.1) { nBorde++; borde = Math.max(borde, Math.hypot(p3[3 * i] - q[0], p3[3 * i + 1] - q[1], p3[3 * i + 2] - q[2])); }
            }
            e.transformar(0, 0, 0, 0, 0, 0, 1, 1, 1);
            const p4 = e.posiciones;
            let vuelta = 0;
            for (let i = 0; i < p0.length; i++) vuelta = Math.max(vuelta, Math.abs(p4[i] - p0[i]));
            anota({ titulo: '11. Mover la anatomía: subir 0,5 mm y volver', ok: Math.abs(cuspide - 0.5) < 0.05 && intra2 === 0 && nBorde > 0 && borde < 0.05 && vuelta < 1e-5,
                detalle: `la cúspide se movió ${(1000 * cuspide).toFixed(0)} µm · el intradós ${(1000 * intra2).toFixed(1)} µm · el borde junto al margen ${(1000 * borde).toFixed(1)} µm (${nBorde} vértices) · al volver a 0 quedan ${(1000 * vuelta).toFixed(3)} µm` });
            // 11b. MODELADO POR ZONAS (el «morphing anatómico» de Apex). Cúspides +0,8: lo externo sube, el intradós no se
            // mueve. Fosa −1,2 (lo más hondo que permite): Apex no cuida el espesor acá y nosotros sí, así que el Motor
            // tiene que medir 0 puntos bajo el mínimo. CONTRAPRUEBA de que el tope trabajó: algún vértice de la fosa bajó
            // menos de lo que pedía la zona. Volver a 0 da la de partida.
            e.fijar_transformacion();
            e.zonas(0.8, 0, 0);
            const pz = e.posiciones;
            let subeZ = 0, intraZ = 0;
            for (let i = 0; i < ext.length; i++) {
                const m = Math.hypot(pz[3 * i] - p0[3 * i], pz[3 * i + 1] - p0[3 * i + 1], pz[3 * i + 2] - p0[3 * i + 2]);
                if (ext[i]) subeZ = Math.max(subeZ, m); else intraZ = Math.max(intraZ, m);
            }
            const frenados = e.zonas(0, -1.2, 0);
            const pf = e.posiciones;
            let bajaMax = 0;
            for (let i = 0; i < ext.length; i++) if (ext[i]) bajaMax = Math.max(bajaMax, Math.hypot(pf[3 * i] - p0[3 * i], pf[3 * i + 1] - p0[3 * i + 1], pf[3 * i + 2] - p0[3 * i + 2]));
            const sf = e.terminar();
            const rz = await medirS(sf);
            sf.free();
            const hz = rz.ok ? rz.resultado : null;
            e.zonas(0, 0, 0);
            const pv = e.posiciones;
            let vueltaZ = 0;
            for (let i = 0; i < p0.length; i++) vueltaZ = Math.max(vueltaZ, Math.abs(pv[i] - p0[i]));
            anota({ titulo: '11b. Zonas: cúspides +0,8, fosa −1,2 sin bajar del mínimo, y volver',
                ok: subeZ > 0.3 && intraZ === 0 && !!hz && (hz.espesor?.bajo_minimo ?? 1) === 0 && !!hz.estanca && frenados > 0 && vueltaZ < 1e-5,
                detalle: hz ? `cúspides: lo externo subió hasta ${(1000 * subeZ).toFixed(0)} µm, el intradós ${(1000 * intraZ).toFixed(1)} µm · fosa −1,2: bajó hasta ${(1000 * bajaMax).toFixed(0)} µm y el tope del espesor frenó ${frenados} puntos, el Motor mide espesor mín ${(1000 * (hz.espesor?.min_mm ?? 0)).toFixed(0)} µm (${hz.espesor?.bajo_minimo} bajo ${COTAS.espesor_mm * 1000}), estanca ${hz.estanca ? 'sí' : 'no'} · al volver a 0 quedan ${(1000 * vueltaZ).toFixed(3)} µm` : (rz as { ok: false; error: string }).error });
            // 11c. PUNTA DE CUCHILLO, DESHACER Y REHACER (14/12). Cinco toques de 50 µm con radio 0,6 sobre la cúspide más alta,
            // cada uno donde quedó la superficie (como el rayo del mouse): la cúspide baja (hasta 250 µm, menos si la frena el
            // espesor), el intradós no se mueve y el Motor no mide nada bajo el mínimo. Deshacer vuelve EXACTAMENTE a la de
            // partida y rehacer EXACTAMENTE a la tallada.
            e.fijar_transformacion();
            const pa = e.posiciones;          // lo de antes del corte (las zonas en 0 dejan 0,002 µm de diferencia con p0)
            e.empezar_trazo();
            for (let n = 0; n < 5; n++) { const q = e.posiciones; e.pincel(q[3 * k], q[3 * k + 1], q[3 * k + 2], 5, 0.6, 0.05); }
            const pk = e.posiciones;
            let intraK = 0;
            for (let i = 0; i < ext.length; i++) if (!ext[i]) intraK = Math.max(intraK, Math.hypot(pk[3 * i] - p0[3 * i], pk[3 * i + 1] - p0[3 * i + 1], pk[3 * i + 2] - p0[3 * i + 2]));
            const bajoK = -((pk[3 * k] - pa[3 * k]) * dir[0] + (pk[3 * k + 1] - pa[3 * k + 1]) * dir[1] + (pk[3 * k + 2] - pa[3 * k + 2]) * dir[2]);
            const sk = e.terminar();
            const rk = await medirS(sk);
            sk.free();
            const hk = rk.ok ? rk.resultado : null;
            e.deshacer();
            const pd = e.posiciones;
            let difD = 0;
            for (let i = 0; i < pa.length; i++) difD = Math.max(difD, Math.abs(pd[i] - pa[i]));
            const rehizo = e.rehacer();
            const pr = e.posiciones;
            let difR = 0;
            for (let i = 0; i < pk.length; i++) difR = Math.max(difR, Math.abs(pr[i] - pk[i]));
            anota({ titulo: '11c. Cuchillo sobre la cúspide, deshacer y rehacer',
                ok: bajoK > 0.05 && bajoK <= 0.25 + 1e-4 && intraK === 0 && !!hk && (hk.espesor?.bajo_minimo ?? 1) === 0 && difD === 0 && rehizo && difR === 0,
                detalle: hk ? `la cúspide bajó ${(1000 * bajoK).toFixed(0)} µm (5 × 50) · el intradós ${(1000 * intraK).toFixed(1)} µm · el Motor mide espesor mín ${(1000 * (hk.espesor?.min_mm ?? 0)).toFixed(0)} µm (${hk.espesor?.bajo_minimo} bajo) · deshacer deja ${(1000 * difD).toFixed(3)} µm, rehacer ${(1000 * difR).toFixed(3)} µm` : (rk as { ok: false; error: string }).error });
            e.deshacer();
            // 11d. DEJAR FIJAS LAS PUNTAS DE LAS CÚSPIDES. En un molar tiene que haber al menos 3. «Agregar» sobre la punta más
            // alta no la mueve, y sí mueve lo que está a 1,2–1,4 mm (fuera del radio fijo, 1 mm; pincel de 2,5 para que llegue).
            // CONTRAPRUEBA: soltando lo fijo, el mismo trazo sí la mueve.
            const pts = e.fijar(true, false);
            const nP = pts.length / 3;
            let t = 0;
            for (let j = 1; j < nP; j++) if (pts[3 * j] * dir[0] + pts[3 * j + 1] * dir[1] + pts[3 * j + 2] * dir[2] > pts[3 * t] * dir[0] + pts[3 * t + 1] * dir[1] + pts[3 * t + 2] * dir[2]) t = j;
            const P = [pts[3 * t], pts[3 * t + 1], pts[3 * t + 2]];
            let iP = 0, dP = Infinity;
            for (let i = 0; i < ext.length; i++) { const d = Math.hypot(p0[3 * i] - P[0], p0[3 * i + 1] - P[1], p0[3 * i + 2] - P[2]); if (d < dP) { dP = d; iP = i; } }
            const trazo = () => { e.empezar_trazo(); for (let n = 0; n < 3; n++) e.pincel(P[0], P[1], P[2], 0, 2.5, 0.05); };
            trazo();
            const pl = e.posiciones;
            const movi = (a: Float32Array, i: number) => Math.hypot(a[3 * i] - p0[3 * i], a[3 * i + 1] - p0[3 * i + 1], a[3 * i + 2] - p0[3 * i + 2]);
            let anillo = 0;
            for (let i = 0; i < ext.length; i++) if (ext[i]) { const d = Math.hypot(p0[3 * i] - P[0], p0[3 * i + 1] - P[1], p0[3 * i + 2] - P[2]); if (d > 1.2 && d < 1.4) anillo = Math.max(anillo, movi(pl, i)); }
            const puntaFija = movi(pl, iP);
            e.deshacer();
            e.fijar(false, false);
            trazo();
            const puntaLibre = movi(e.posiciones, iP);
            e.deshacer();
            anota({ titulo: '11d. Dejar fijas las puntas de las cúspides', ok: nP >= 3 && puntaFija < 1e-6 && anillo > 0.01 && puntaLibre > 0.02,
                detalle: `${nP} puntas · con la punta más alta fija, «Agregar» la movió ${(1000 * puntaFija).toFixed(3)} µm y a 1,2–1,4 mm hasta ${(1000 * anillo).toFixed(0)} µm · sin fijar, la punta se movió ${(1000 * puntaLibre).toFixed(0)} µm` });
            // 11e. PINTAR Y TIRAR. Se pinta «se mueve» una bola de 1,5 mm en la cúspide más alta y se tira 0,3 mm a lo largo del
            // eje oclusal: esa cúspide sube 0,3 exacto, lo que está a más de 1,5 + 1 (banda) mm no se mueve, el intradós
            // tampoco, y el Motor no mide nada bajo el mínimo. Un vértice de la banda pintado «quieto» no se mueve.
            // Deshacer vuelve exacto.
            const pb = e.posiciones;
            const K = [pb[3 * k], pb[3 * k + 1], pb[3 * k + 2]];
            const pintadosM = e.pintar(K[0], K[1], K[2], 1.5, 1);
            e.banda(1.0);
            let iq = -1;
            for (let i = 0; i < ext.length && iq < 0; i++) if (ext[i]) { const d = Math.hypot(pb[3 * i] - K[0], pb[3 * i + 1] - K[1], pb[3 * i + 2] - K[2]); if (d > 1.9 && d < 2.1) iq = i; }
            e.pintar(pb[3 * iq], pb[3 * iq + 1], pb[3 * iq + 2], 0.2, 0);
            e.tirar(0.3 * dir[0], 0.3 * dir[1], 0.3 * dir[2], false);
            const pt = e.posiciones;
            const mv = (i: number) => Math.hypot(pt[3 * i] - pb[3 * i], pt[3 * i + 1] - pb[3 * i + 1], pt[3 * i + 2] - pb[3 * i + 2]);
            let lejosT = 0, intraT = 0;
            for (let i = 0; i < ext.length; i++) {
                const d = Math.hypot(pb[3 * i] - K[0], pb[3 * i + 1] - K[1], pb[3 * i + 2] - K[2]);
                if (!ext[i]) intraT = Math.max(intraT, mv(i)); else if (d > 2.6) lejosT = Math.max(lejosT, mv(i));
            }
            const st = e.terminar();
            const rt = await medirS(st);
            st.free();
            const ht = rt.ok ? rt.resultado : null;
            e.deshacer();
            const pu = e.posiciones;
            let difT = 0;
            for (let i = 0; i < pb.length; i++) difT = Math.max(difT, Math.abs(pu[i] - pb[i]));
            e.limpiar_pintura();
            anota({ titulo: '11e. Pintar y tirar 0,3 mm la cúspide',
                ok: pintadosM > 0 && Math.abs(mv(k) - 0.3) < 1e-4 && lejosT === 0 && intraT === 0 && mv(iq) === 0 && !!ht && (ht.espesor?.bajo_minimo ?? 1) === 0 && difT === 0,
                detalle: ht ? `${pintadosM} vértices pintados · la cúspide subió ${(1000 * mv(k)).toFixed(1)} µm · a más de 2,6 mm ${(1000 * lejosT).toFixed(1)} µm · el pintado quieto ${(1000 * mv(iq)).toFixed(1)} µm · el intradós ${(1000 * intraT).toFixed(1)} µm · el Motor: espesor mín ${(1000 * (ht.espesor?.min_mm ?? 0)).toFixed(0)} µm (${ht.espesor?.bajo_minimo} bajo), estanca ${ht.estanca ? 'sí' : 'no'} · deshacer deja ${(1000 * difT).toFixed(3)} µm` : (rt as { ok: false; error: string }).error });
            // 11f. ABRASIÓN 0,3 mm: la cúspide más alta baja 0,3 sobre el eje de inserción (la faceta), el intradós no se mueve
            // y el Motor no mide nada bajo el mínimo; volver a 0 da la de partida.
            const pc = e.posiciones;
            const ax = Array.from(s3.eje.length === 3 ? s3.eje : dir);
            const alto = (a: Float32Array) => { let m = -Infinity; for (let i = 0; i < ext.length; i++) if (ext[i]) m = Math.max(m, a[3 * i] * ax[0] + a[3 * i + 1] * ax[1] + a[3 * i + 2] * ax[2]); return m; };
            const nAb = e.abrasion(0.3, false);
            const pab = e.posiciones;
            let intraA = 0;
            for (let i = 0; i < ext.length; i++) if (!ext[i]) intraA = Math.max(intraA, Math.hypot(pab[3 * i] - pc[3 * i], pab[3 * i + 1] - pc[3 * i + 1], pab[3 * i + 2] - pc[3 * i + 2]));
            const bajoA = alto(pc) - alto(pab);
            const sa = e.terminar();
            const rab = await medirS(sa);
            sa.free();
            const ha = rab.ok ? rab.resultado : null;
            e.abrasion(0, false);
            const p0a = e.posiciones;
            let vueltaA = 0;
            for (let i = 0; i < pc.length; i++) vueltaA = Math.max(vueltaA, Math.abs(p0a[i] - pc[i]));
            anota({ titulo: '11f. Abrasión 0,3 mm de las cúspides, y volver',
                ok: nAb >= 3 && bajoA > 0.2 && bajoA <= 0.3 + 1e-3 && intraA === 0 && !!ha && (ha.espesor?.bajo_minimo ?? 1) === 0 && vueltaA === 0,
                detalle: ha ? `${nAb} puntas · lo más alto bajó ${(1000 * bajoA).toFixed(0)} µm (sobre el eje de la cáscara) · el intradós ${(1000 * intraA).toFixed(1)} µm · el Motor: espesor mín ${(1000 * (ha.espesor?.min_mm ?? 0)).toFixed(0)} µm (${ha.espesor?.bajo_minimo} bajo) · al volver a 0 quedan ${(1000 * vueltaA).toFixed(3)} µm` : (rab as { ok: false; error: string }).error });
            // 11g. SUBDIVIDIR bajo el pincel en la cúspide más alta: suma vértices sin mover ninguno de los de antes, el
            // intradós sigue igual, la pieza sigue estanca para el Motor y deshacer vuelve a la malla de antes (con sus
            // vértices); después el pincel anda sobre la malla nueva
            const pg = e.posiciones, ng = pg.length / 3;
            const Kg = [pg[3 * k], pg[3 * k + 1], pg[3 * k + 2]];
            e.empezar_trazo();
            for (let i = 0; i < 4; i++) e.pincel(Kg[0], Kg[1], Kg[2], 6, 1.5, 0);
            const ps = e.posiciones;
            let movidos = 0;
            for (let i = 0; i < pg.length; i++) movidos = Math.max(movidos, Math.abs(ps[i] - pg[i]));
            const nuevosG = ps.length / 3 - ng;
            e.pincel(Kg[0], Kg[1], Kg[2], 0, 1.5, 0.03);
            const sg = e.terminar();
            const rg = await medirS(sg);
            sg.free();
            const hg = rg.ok ? rg.resultado : null;
            e.deshacer();
            const pdg = e.posiciones;
            let difG = pdg.length === pg.length ? 0 : Infinity;
            if (difG === 0) for (let i = 0; i < pg.length; i++) difG = Math.max(difG, Math.abs(pdg[i] - pg[i]));
            anota({ titulo: '11g. Subdividir bajo el pincel, agregar y deshacer',
                ok: nuevosG > 0 && movidos === 0 && !!hg && !!hg.estanca && (hg.espesor?.bajo_minimo ?? 1) === 0 && difG === 0,
                detalle: hg ? `${nuevosG} vértices nuevos · los de antes se movieron ${(1000 * movidos).toFixed(3)} µm · después de agregar, el Motor: estanca ${hg.estanca ? 'sí' : 'no'}, ${hg.espesor?.bajo_minimo} bajo el mínimo · deshacer vuelve a ${pdg.length / 3} vértices (antes ${ng}), ${(1000 * difG).toFixed(3)} µm` : (rg as { ok: false; error: string }).error });
            // 11h. RECORTAR CONTRA LO DE AL LADO: se agrega 1 mm en la cúspide más alta (10 × 0,1, se mete en el antagonista) y
            // «recortar» con las holguras del arnés (contacto justo) la saca: después no queda nada más cerca que la
            // holgura (fuera de lo que frena el espesor mínimo), el intradós no se mueve, el Motor no mide nada bajo el
            // mínimo, y deshacer vuelve a la de antes de recortar
            const antBytes = new Uint8Array(await (await fetch(archivoDelMotor(ant.stl!))).arrayBuffer());
            const tri = e.entorno(bytes, antBytes);
            const ph = e.posiciones;
            const Kh = [ph[3 * k], ph[3 * k + 1], ph[3 * k + 2]];
            e.empezar_trazo();
            for (let i = 0; i < 10; i++) e.pincel(Kh[0], Kh[1], Kh[2], 0, 1.5, 0.1);
            const pAg = e.posiciones;
            const rr = e.recortar(DISTANCIAS.vecino_mm, DISTANCIAS.antagonista_mm);
            const pRec = e.posiciones;
            let intraH = 0;
            for (let i = 0; i < ext.length; i++) if (!ext[i]) intraH = Math.max(intraH, Math.hypot(pRec[3 * i] - pAg[3 * i], pRec[3 * i + 1] - pAg[3 * i + 1], pRec[3 * i + 2] - pAg[3 * i + 2]));
            const sh = e.terminar();
            const rh = await medirS(sh);
            sh.free();
            const hh = rh.ok ? rh.resultado : null;
            e.deshacer();
            const pu2 = e.posiciones;
            let difH = 0;
            for (let i = 0; i < pAg.length; i++) difH = Math.max(difH, Math.abs(pu2[i] - pAg[i]));
            anota({ titulo: '11h. Agregar 1 mm en la cúspide y recortar contra el antagonista y los vecinos',
                ok: tri[0] > 0 && tri[1] > 0 && rr[0] > 0 && rr[2] + rr[3] <= rr[1] && intraH === 0 && !!hh && (hh.espesor?.bajo_minimo ?? 1) === 0 && difH === 0,
                detalle: hh ? `alrededor: ${tri[0]} triángulos de la arcada, ${tri[1]} del antagonista · recortó ${rr[0]} vértices, el espesor frenó ${rr[1]} · siguen cerca: vecinos ${rr[2]}, antagonista ${rr[3]} · intradós ${(1000 * intraH).toFixed(1)} µm · el Motor: ${hh.espesor?.bajo_minimo} bajo el mínimo · deshacer ${(1000 * difH).toFixed(3)} µm` : (rh as { ok: false; error: string }).error });
            // 11i. DISCO DE CORTE sobre la cúspide más alta: colocado ahí, 0,2 mm de profundidad, radio 1,5. Lo cortado queda
            // sobre el plano (a 0,2 del clic, por debajo), el intradós no se mueve, el Motor no mide nada bajo el mínimo,
            // inclinarlo 15° cambia el corte y deshacer vuelve exacto
            const pi_ = e.posiciones;
            const Ki = [pi_[3 * k], pi_[3 * k + 1], pi_[3 * k + 2]];
            const nI = e.disco_colocar(Ki[0], Ki[1], Ki[2]);
            const [cI] = e.disco(0.2, 0, 0, 1.5);
            const pDisco = e.posiciones;
            const o = [Ki[0] - 0.2 * nI[0], Ki[1] - 0.2 * nI[1], Ki[2] - 0.2 * nI[2]];
            let sobre = 0, intraI = 0;
            for (let i = 0; i < ext.length; i++) {
                const h = (pDisco[3 * i] - o[0]) * nI[0] + (pDisco[3 * i + 1] - o[1]) * nI[1] + (pDisco[3 * i + 2] - o[2]) * nI[2];
                if (ext[i]) sobre = Math.max(sobre, h);
                else intraI = Math.max(intraI, Math.hypot(pDisco[3 * i] - pi_[3 * i], pDisco[3 * i + 1] - pi_[3 * i + 1], pDisco[3 * i + 2] - pi_[3 * i + 2]));
            }
            const [cI2] = e.disco(0.2, 15, 0, 1.5);
            const pd2 = e.posiciones;
            let cambio = 0;
            for (let i = 0; i < pDisco.length; i++) cambio = Math.max(cambio, Math.abs(pd2[i] - pDisco[i]));
            e.disco(0.2, 0, 0, 1.5);
            const si_ = e.terminar();
            const ri_ = await medirS(si_);
            si_.free();
            const hi_ = ri_.ok ? ri_.resultado : null;
            e.disco_soltar();
            e.deshacer();
            const pdu = e.posiciones;
            let difI = 0;
            for (let i = 0; i < pi_.length; i++) difI = Math.max(difI, Math.abs(pdu[i] - pi_[i]));
            anota({ titulo: '11i. Disco de corte sobre la cúspide (0,2 mm, y 15° inclinado)',
                ok: cI > 0 && sobre <= 1e-4 && intraI === 0 && cambio > 0.005 && !!hi_ && (hi_.espesor?.bajo_minimo ?? 1) === 0 && difI === 0,
                detalle: hi_ ? `cortó ${cI} vértices (inclinado, ${cI2}) · lo más afuera del plano ${(1000 * sobre).toFixed(2)} µm · inclinarlo movió hasta ${(1000 * cambio).toFixed(0)} µm · intradós ${(1000 * intraI).toFixed(1)} µm · el Motor: ${hi_.espesor?.bajo_minimo} bajo el mínimo · deshacer ${(1000 * difI).toFixed(3)} µm` : (ri_ as { ok: false; error: string }).error });
            e.free();
            // 12. EL MAPA DE ESPESOR (fase 7, #13) sobre la cáscara reforzada: el Motor midió 0 puntos bajo el mínimo lejos del
            // margen. El mapa de Apex (rayos por la normal; los de respaldo ×0,98) se equivoca hacia lo FINO: −1,2 % en la
            // cáscara analítica r5/r4, −2,7 % acá con la corona adaptada (584 contra 600). Lo que no puede es ser optimista: su mínimo
            // no pasa del exacto (+5 µm), ni se aleja más del 5 % hacia abajo, ni deja vértices sin dato.
            const mapa = rs.mapa_espesor(s3.posiciones, s3.indices);
            const ext3 = s3.externos, pos3 = s3.posiciones, curva3 = ternas(ctl.curva());
            const lejos: number[] = [];
            let sinDato = 0, dondeMin = '';
            for (let i = 0; i < ext3.length; i++) {
                if (!ext3[i]) continue;
                const dm = Math.min(...curva3.map((c) => Math.hypot(c[0] - pos3[3 * i], c[1] - pos3[3 * i + 1], c[2] - pos3[3 * i + 2])));
                if (dm < COTAS.rampa_mm + 0.5) continue;   // la misma zona que excluye el Motor (`medir_solido`: rampa + 0,5 mm)
                if (Number.isNaN(mapa[i])) sinDato++; else { lejos.push(mapa[i]); if (mapa[i] < 0.3) dondeMin += ` [${mapa[i].toFixed(3)} a ${dm.toFixed(2)} mm del margen]`; }
            }
            lejos.sort((a, b) => a - b);
            anota({ titulo: '12. Mapa de espesor (lejos del margen)', ok: lejos[0] <= exacto + 0.005 && lejos[0] >= 0.95 * exacto && sinDato === 0,
                detalle: `${lejos.length} vértices externos: mínimo ${(1000 * lejos[0]).toFixed(0)} µm (el Motor, exacto, ${(1000 * exacto).toFixed(0)} µm), p05 ${(1000 * lejos[Math.floor(0.05 * lejos.length)]).toFixed(0)} µm · ${sinDato} sin dato${dondeMin.slice(0, 300)}` });
            const col = new Float32Array(mapa.length * 3);
            mapa.forEach((v, i) => col.set(Number.isNaN(v) ? [0.5, 0.5, 0.5] : v < COTAS.espesor_mm ? [0.95, 0.2, 0.2] : v < COTAS.espesor_mm + 0.3 ? [0.95, 0.8, 0.2] : [0.25, 0.75, 0.4], 3 * i));
            esc.current?.free();
            esc.current = new rs.Esculpidor(s3);
            setLienzo({ url: archivoDelMotor(arc.archivo), vivo: { posiciones: esc.current.posiciones, indices: esc.current.indices, version: 0, colores: col } });
            setToques(0);
            s.free(); s2.free(); s3.free(); ctl.free();
        } catch (e) {
            anota({ titulo: 'Error', ok: false, detalle: (e as Error).message });
        } finally {
            setCorriendo(false);
        }
    };

    return (
        <div className="fixed inset-0 bg-app text-body p-6 overflow-auto">
            <h1 className="text-lg font-black">Prueba del sólido, de punta a punta</h1>
            <p className="text-[13px] text-muted mt-1">Herramienta interna. Caso del banco con el margen verdadero; cotas del arnés, no clínicas.</p>
            <div className="mt-4 flex items-center gap-2">
                <select id="caso-prueba" value={caso} onChange={(e) => setCaso(e.target.value)} className="h-8 rounded-md bg-surface border border-line px-2 text-[13px]">
                    {['011_16', '012_21', '013_14', '012_14', '012_16'].map((c) => <option key={c}>{c}</option>)}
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
            {lienzo && (
                <div className="mt-4 max-w-3xl">
                    <div className="text-[13px] text-muted mb-1">Esculpir (agregar, 1,5 mm, 30 µm): arrastrá sobre la corona. Toques: <b id="toques">{toques}</b></div>
                    <div className="relative h-[420px] rounded-xl overflow-hidden border border-line bg-black">
                        <LienzoCAD url={lienzo.url} piezaViva={lienzo.vivo}
                            onEsculpir={{
                                tocar: (p, _q, inicio) => {
                                    const e = esc.current;
                                    if (!e) return;
                                    if (inicio) e.empezar_trazo();
                                    if (p) { e.pincel(p[0], p[1], p[2], 0, 1.5, 0.03); setToques((n) => n + 1); }
                                    setLienzo((l) => l && { ...l, vivo: { posiciones: e.posiciones, indices: l.vivo.indices, version: l.vivo.version + 1 } });
                                },
                                soltar: () => {},
                            }} />
                    </div>
                </div>
            )}
        </div>
    );
};
