/**
 * PRUEBA DE PUNTA A PUNTA DEL PUENTE (herramienta interna, `?pantalla=prueba-puente`). Fase 5 de docs/general-apex.md.
 *
 * Dos casos del banco del MISMO paciente salen del mismo escaneo (012_14 y 012_16: mismas coordenadas), así que dan un
 * puente 14-15-16 real. La cadena:
 *   1. por pilar, lo mismo que `?pantalla=prueba-solido`: arcada (con nombre propio), margen de Apex con 8 anclajes del
 *      verdadero, corona, oclusión;
 *   2. el eje del puente = la media de los ejes de inserción de los dos pilares (los que deja la auditoría de Apex), y
 *      la cáscara de cada pilar POR ESE EJE (un puente entra por uno solo: si Apex lo tiene que corregir en un pilar,
 *      no hay eje común y la prueba para); el Motor mide cada sólido (cemento real);
 *   3. el póntico de biblioteca en el hueco (`colocar_pontico`, Rust) y su oclusión contra el antagonista y los dos
 *      pilares (`oclusion_pontico`, Motor);
 *   4. la fusión (`Puente.fusionar`, Rust: conectores de 9 mm², cota del arnés) y la medida (`medir_puente`, Motor):
 *      estanco, área REAL de cada conector, intradós de cada pilar intacto, antagonista.
 */
import React, { useState } from 'react';
import { LienzoCAD } from '../diseno/LienzoCAD';
import { archivoDelMotor, pedir } from '../../motor';
import type { Corona, EnciaPuente, MallaAbierta, Margen, Oclusion, PuenteMedido } from '../../motor';
import { armarPuente, um, type PilarPuente } from './armarPuente';
import { geometria } from '../../geometria/geometria';
import type { ControladorMargen } from '../../geometria/pkg/dentalcore_cad_geometria.js';

const BANCO = '~/Desktop/datasets/banco_preparaciones/casos';
// Cotas y distancias del ARNÉS (Motor/medir_banco.py), declaradas como tales: NO son clínicas.
/** STL binario → posiciones e índices, soldando los vértices repetidos (en el STL cada triángulo trae los suyos). */
function deStl(b: Uint8Array): { posiciones: number[]; indices: number[] } {
    const dv = new DataView(b.buffer, b.byteOffset, b.byteLength), n = dv.getUint32(80, true);
    const ids = new Map<string, number>(), posiciones: number[] = [], indices: number[] = [];
    for (let t = 0; t < n; t++) for (let k = 0; k < 3; k++) {
        const o = 84 + 50 * t + 12 + 12 * k, x = dv.getFloat32(o, true), y = dv.getFloat32(o + 4, true), z = dv.getFloat32(o + 8, true);
        const clave = `${x},${y},${z}`;
        let i = ids.get(clave);
        if (i === undefined) { i = posiciones.length / 3; ids.set(clave, i); posiciones.push(x, y, z); }
        indices.push(i);
    }
    return { posiciones, indices };
}

const DISTANCIAS = { antagonista_mm: 0, vecino_mm: 0, entrada_vecino_mm: 0.05, fuente: 'arnés del banco: contacto justo, NO clínico (prueba interna)' };
const COTAS = { espaciador_mm: 0.045, margen_mm: 0.02, rampa_mm: 1.0, espesor_mm: 0.6, fresa_mm: 0, fuente: 'valores del arnés de medición, no clínicos (prueba interna)' };
const CONECTOR = { area_mm2: 9, fuente: 'área por defecto de Apex, sólo para medir (prueba interna, NO clínica)' };

// el póntico sobre el reborde (sólo en el caso virtual, que tiene reborde): apoyado, valor del arnés
const SEPARACION = { mm: 0, fuente: 'arnés: póntico apoyado, NO clínico (prueba interna)' };
// el caso virtual de puente (`Motor/puente_virtual.py`): UNA arcada con los dos pilares tallados y un reborde en el medio
const PUENTES = '~/Desktop/datasets/banco_preparaciones/puentes';
// los fabricados después del banco (el banco es de sólo lectura): otro paciente para lo medido en un solo caso
const PUENTES_EXTRA = '~/Desktop/datasets/puentes_virtuales_extra';

type Paso = { titulo: string; ok: boolean; detalle: string };

export const PruebaPuente: React.FC = () => {
    const [pac, setPac] = useState('012');
    const [modo, setModo] = useState<'banco' | 'virtual'>('banco');
    // apagado: el reborde virtual es una membrana más alta que los márgenes; apoyar el póntico ahí no representa un reborde real
    const [conEncia, setConEncia] = useState(false);
    // el refuerzo por zona (mm más en el tercio oclusal de cada pilar), para medirlo: 0 = un solo mínimo
    const [incremento, setIncremento] = useState(0);
    // el espesor mínimo y el conector, para reproducir lo de la pantalla de diseño (ZirCAD 1,0 mm, 12 mm²; deuda 09/12)
    const [espesor, setEspesor] = useState(COTAS.espesor_mm);
    // la fresa (diámetro): 0 = sin compensar; con fresa, la unión de pilares descarta las migas más chicas que su punta
    const [fresa, setFresa] = useState(COTAS.fresa_mm);
    const [areaConector, setAreaConector] = useState(CONECTOR.area_mm2);
    // vueltas de la fusión: con 1 el conector suele quedar angosto y se ve el agrandado del Motor
    const [vueltas, setVueltas] = useState(6);
    // la carpeta del caso: el tramo y, si los pilares no son el primero y el último, `_p` y cuáles (puente_virtual.py --pilares)
    const [carpeta, setCarpeta] = useState('14-15-16');
    const tramo = carpeta.split('_')[0].split('-').map(Number);
    const [pasos, setPasos] = useState<Paso[]>([]);
    const [corriendo, setCorriendo] = useState(false);
    const [lienzo, setLienzo] = useState<{ url: string; vivo: { posiciones: Float32Array; indices: Uint32Array; version: number }; oclusal?: number[] } | null>(null);

    const correr = async () => {
        setCorriendo(true);
        setLienzo(null);
        const log: Paso[] = [];
        const anota = (p: Paso) => { log.push(p); setPasos([...log]); return p.ok; };
        try {
            const rs = await geometria();
            const fa = tramo[0], fb = tramo[tramo.length - 1];
            const ternas = (a: Float32Array) => Array.from({ length: a.length / 3 }, (_, i) => [a[3 * i], a[3 * i + 1], a[3 * i + 2]]);
            const virtual = modo === 'virtual';
            let carpetaV = `${PUENTES}/${pac}_${carpeta}`;
            let rn = await pedir<MallaAbierta>('abrir_malla', virtual ? { ruta: `${carpetaV}/arcada_inferior.stl`, nombre: `antagonista_v${pac}` }
                : { ruta: `${BANCO}/${pac}_${fa}/antagonista.stl`, nombre: `antagonista_${pac}` });
            if (virtual && !rn.ok) {
                carpetaV = `${PUENTES_EXTRA}/${pac}_${carpeta}`;
                rn = await pedir<MallaAbierta>('abrir_malla', { ruta: `${carpetaV}/arcada_inferior.stl`, nombre: `antagonista_v${pac}` });
            }
            if (!anota({ titulo: '0. El antagonista', ok: rn.ok, detalle: rn.ok ? rn.resultado.malla : rn.error })) return;
            const ant = (rn as { ok: true; resultado: MallaAbierta }).resultado;
            // en el virtual, los dos pilares están en la MISMA arcada (como en la pantalla de diseño): un controlador por pilar,
            // el margen del Motor se pisa con el del siguiente y la corona en oclusión se lee apenas sale (el archivo también)
            const verdadV = virtual ? ((await (await fetch(`/_banco/puentes/${pac}_${carpeta}/verdad.json`)).json()) as { pilares: Record<string, { margen_mm: number[][] }>; pilares_fdi?: number[] }) : null;
            // los pilares: los del caso virtual (puede haber uno intermedio); en el banco, el primero y el último
            const fdiPilares = verdadV?.pilares_fdi ?? [fa, fb];
            const tramos = fdiPilares.slice(0, -1).map((a, i) => tramo.slice(tramo.indexOf(a) + 1, tramo.indexOf(fdiPilares[i + 1])));
            const unaArcada = virtual ? await pedir<MallaAbierta>('abrir_malla', { ruta: `${carpetaV}/arcada_superior_preparada.stl`, nombre: `arcada_v${pac}` }) : null;

            // 1. por pilar: arcada, margen, corona, oclusión
            const pilares: { fdi: number; arc: MallaAbierta; ctl: ControladorMargen; cor: Corona; bytes: Uint8Array }[] = [];
            for (const fdi of fdiPilares) {
                const caso = `${pac}_${fdi}`;
                const ra = unaArcada ?? await pedir<MallaAbierta>('abrir_malla', { ruta: `${BANCO}/${caso}/arcada_preparada.stl`, nombre: `arcada_${caso}` });
                if (!anota({ titulo: `1. Pilar ${fdi}: arcada`, ok: ra.ok && !!ra.resultado.stl, detalle: ra.ok ? `${ra.resultado.malla} · ${ra.resultado.triangulos} triángulos` : ra.error })) return;
                const arc = (ra as { ok: true; resultado: MallaAbierta }).resultado;
                const ctl = new rs.ControladorMargen(new Uint8Array(await (await fetch(archivoDelMotor(arc.stl!))).arrayBuffer()));
                const m = verdadV ? verdadV.pilares[String(fdi)].margen_mm
                    : ((await (await fetch(`/_banco/${caso}/verdad.json`)).json()) as { margen_mm: number[][] }).margen_mm;
                for (let k = 0; k < 8; k++) { const p = m[Math.floor((k * m.length) / 8)]; ctl.agregar(p[0], p[1], p[2], true, false); }
                const rf = await pedir<Margen>('fijar_margen', { malla: arc.malla, puntos: ternas(ctl.curva()), anclajes: ternas(ctl.nodos()) });
                if (!anota({ titulo: `   margen (8 anclajes del verdadero)`, ok: rf.ok && rf.resultado.aprueba, detalle: rf.ok ? `se despega ${um(rf.resultado.separacion?.max_mm)}` : rf.error })) return;
                // el giro: el que propone el contorno de la arcada, confirmado (lo que haría la persona mirándola); con 0 fijo un
            // central superior quedaba girado 90° (012_21)
            const r0 = await pedir<Corona>('corona', { malla: arc.malla, antagonista: ant.malla, fdi, cascara: 'apex' });
            const giro = r0.ok ? r0.resultado.giro_propuesto_grados ?? 0 : 0;
            const rc = await pedir<Corona>('corona', { malla: arc.malla, antagonista: ant.malla, fdi, giro_grados: giro, cascara: 'apex' });
                if (!anota({ titulo: `   corona ${fdi}`, ok: rc.ok && !!rc.resultado.stl, detalle: rc.ok ? `ajuste cervical ${um(rc.resultado.ajuste_cervical_mm)} · ${rc.resultado.avisos.join(' ')}` : rc.error })) return;
                // en el virtual, las coronas vecinas nuevas son las de ESTA corrida: sin mandarlas, el Motor usa las que guardó
                // en la arcada, que pueden ser de una corrida anterior (el 16 de 013 se ajustaba contra el 17 viejo: el mismo
                // puente aprobaba o no según qué se había corrido antes; 11/12)
                const ro = await pedir<Oclusion>('oclusion', { malla: arc.malla, ...DISTANCIAS,
                    ...(virtual ? { vecinas_nuevas: pilares.map((q) => ({ fdi: q.fdi, ...deStl(q.bytes) })) } : {}) });
                const oc = ro.ok ? ro.resultado : null;
                if (!anota({ titulo: `   oclusión`, ok: !!oc?.stl, detalle: oc?.medidas ? `antagonista queda ${um(oc.medidas.obstaculos.antagonista?.penetracion_max_mm)} · vecinos ${oc.vecinos?.join(', ')}` : (ro.ok ? ro.resultado.avisos.join(' ') : ro.error) })) return;
                const bytes = new Uint8Array(await (await fetch(archivoDelMotor(oc!.stl!))).arrayBuffer());
                pilares.push({ fdi, arc, ctl, cor: (rc as { ok: true; resultado: Corona }).resultado, bytes });
            }

            // 2–5. el puente: eje común, cáscaras, póntico, fusión y medida (`armarPuente`, lo mismo que la pantalla de diseño)
            const pp: PilarPuente[] = pilares.map((x) => ({ fdi: x.fdi, ctl: x.ctl, malla: x.arc.malla, oclusal: new Float32Array(x.cor.oclusal!), corona: x.bytes }));
            const encia = virtual && conEncia ? { ctl: new rs.ControladorMargen(new Uint8Array(await (await fetch(archivoDelMotor(pilares[0].arc.stl!))).arrayBuffer())),
                malla: pilares[0].arc.malla, separacion_mm: SEPARACION.mm, fuente: SEPARACION.fuente } : undefined;
            const armado = await armarPuente(rs, { pilares: pp, tramos, cotas: { ...COTAS, espesor_mm: espesor, fresa_mm: fresa, incremento_oclusal_mm: incremento }, conector: { ...CONECTOR, area_mm2: areaConector }, vueltas,
                distancias: DISTANCIAS, antagonista: ant.malla, encia }, anota);
            encia?.ctl.free();
            if (!armado) return;
            const { f, solidos, medido: g, eje } = armado;

            // 6. esculpir el puente unido (el `Esculpidor` de la corona sobre `para_esculpir`): 5 toques de 50 µm (radio 3 mm: el conector entero, ±1,5 mm) en la
            // superficie más cercana al conector 14-15 tienen que AGRANDAR su área medida, y los mismos 5 quitando,
            // achicarla; el intradós no se mueve en ninguno. Lo mide el Motor, no el pincel.
            const conectores = armado.conectores;
            // el techo del conector: en su sección (a menos de 0,4 mm del plano por su centro), el punto más alto por el
            // eje. El más cercano al centro es la tronera gingival, al lado del intradós, donde el pincel de Apex no
            // deja quitar (piso: 0,94 × el espesor mínimo contra el intradós)
            const pf = f.posiciones, ex = f.externos, cc = conectores.slice(2, 5), ct = conectores.slice(5, 8);
            let kmin = -1, hmax = -Infinity, dmin = 0;
            for (let i = 0; i < ex.length; i++) {
                if (!ex[i]) continue;
                const d = [pf[3 * i] - cc[0], pf[3 * i + 1] - cc[1], pf[3 * i + 2] - cc[2]];
                if (Math.abs(d[0] * ct[0] + d[1] * ct[1] + d[2] * ct[2]) > 0.4 || Math.hypot(d[0], d[1], d[2]) > 3) continue;
                const h = d[0] * eje[0] + d[1] * eje[1] + d[2] * eje[2];
                if (h > hmax) { hmax = h; kmin = i; dmin = Math.hypot(d[0], d[1], d[2]); }
            }
            const toque = [pf[3 * kmin], pf[3 * kmin + 1], pf[3 * kmin + 2]];
            const medirEsculpido = async (modo: number) => {
                const base = f.para_esculpir(solidos[0], solidos[solidos.length - 1]);
                solidos.slice(1, -1).forEach((s) => f.sumar_pilar(base, s));
                const es = new rs.Esculpidor(base);
                es.empezar_trazo();
                for (let k = 0; k < 5; k++) es.pincel(toque[0], toque[1], toque[2], modo, 3.0, 0.05);
                const t = es.terminar();
                const r = await pedir<PuenteMedido>('medir_puente', {
                    posiciones: Array.from(t.posiciones), indices: Array.from(t.indices), conectores, antagonista: ant.malla,
                    pilares: solidos.map((s) => ({ posiciones: Array.from(s.posiciones), externos: Array.from(s.externos), indices: Array.from(s.indices) })),
                });
                es.free();
                return { t, r: r.ok ? r.resultado : null };
            };
            const a0 = g.conectores?.[0]?.minima_mm2 ?? 0;
            const mas = await medirEsculpido(0), menos = await medirEsculpido(1);
            const aMas = mas.r?.conectores?.[0]?.minima_mm2 ?? 0, aMenos = menos.r?.conectores?.[0]?.minima_mm2 ?? 0;
            const intra = (x: PuenteMedido | null) => Math.max(...(x?.intrados ?? []).map((i) => i.movido_max_mm ?? 1));
            anota({ titulo: '6. Esculpir el puente: el conector 14-15, agregando y quitando', ok: aMas > a0 && aMenos < a0 && intra(mas.r) <= 0.005 && intra(menos.r) <= 0.005 && !!mas.r?.estanco && !!menos.r?.estanco,
                detalle: `toque en el techo del conector, a ${dmin.toFixed(2)} mm de su centro · área ${a0.toFixed(2)} → agregando ${aMas.toFixed(2)} mm² · quitando ${aMenos.toFixed(2)} mm² · intradós movido ${um(intra(mas.r))} / ${um(intra(menos.r))} · ${menos.r?.aprueba ? 'quitando, el Motor lo sigue aprobando' : 'quitando, el Motor: ' + (menos.r?.avisos ?? []).join(' ')}` });
            // 7. el perfil de emergencia sobre el puente unido se niega (abombaría desde el centro de los dos márgenes, en el
            // póntico); sobre un pilar, antes de unir, sí corre (contraprueba)
            const unido = f.para_esculpir(solidos[0], solidos[solidos.length - 1]);
            let negado = '';
            try { unido.emergencia(0.1, 'prueba').free(); } catch (e) { negado = (e as Error).message; }
            unido.free();
            let pilarOk = false;
            try { solidos[0].emergencia(0.1, 'prueba').free(); pilarOk = true; } catch { /* lo dice el detalle */ }
            anota({ titulo: '7. Perfil de emergencia: sobre el puente unido se niega, sobre el pilar corre', ok: negado.includes('más de un margen') && pilarOk,
                detalle: `${negado || 'NO se negó'} · sobre el pilar ${pilarOk ? 'corre' : 'NO corre'}` });
            // 8. la encía rosa debajo del puente recién armado, con sus unidades (sin encerado). Contraprueba: este puente va
            // sobre pilares tallados y apoya en la encía (no perdió tejido), así que el Motor tiene que negarse y decir que el
            // diente está más cerca del reborde que la encía. El caso que sí la lleva (14 dientes sobre un reborde) se mide
            // en Motor/pruebas/encia_puente.py
            const re = await pedir<EnciaPuente>('encia_puente', { malla: pilares[0].arc.malla, eje: Array.from(armado.eje), piezas: armado.piezas,
                cotas: { cubre_mm: 2, separacion_mm: 0.5, eminencia_mm: 0.5, fuente: 'arnés del banco, NO clínico (prueba interna)' } });
            const en = re.ok ? re.resultado : null;
            anota({ titulo: '8. Encía rosa sobre un puente apoyado en la encía: el Motor la arma y se niega a aprobarla, con el porqué', ok: !!en && !en.aprueba && en.avisos.some((x) => x.includes('más cerca que la encía')),
                detalle: en ? `${en.aprueba ? 'el Motor la aprueba' : 'el Motor no la aprueba'} · ${en.medido.pedazos} pedazo(s) · separación mín ${en.medido.separacion?.min_mm.toFixed(2)} mm · eminencias ${en.medido.piezas.map((x) => `${x.fdi}: ${x.eminencia_mm?.toFixed(2)}`).join(', ')} · ${en.avisos.join(' ')}` : (re.ok ? '' : re.error) });
            // 9. la misma, con la cara de abajo convexa (la casilla de la pantalla del puente): el pedido pasa de punta a punta
            // y vuelve la medida por corte; el diente sigue más cerca que la encía y el Motor sigue sin aprobarla
            const rc = await pedir<EnciaPuente>('encia_puente', { malla: pilares[0].arc.malla, eje: Array.from(armado.eje), piezas: armado.piezas,
                cotas: { cubre_mm: 2, separacion_mm: 0.5, base_convexa: true, fuente: 'arnés del banco, NO clínico (prueba interna)' } });
            const ec = rc.ok ? rc.resultado : null;
            anota({ titulo: '9. Con la cara de abajo convexa: vuelve la medida por corte y sigue sin aprobarla', ok: !!ec && !ec.aprueba && !!ec.medido.base?.convexa && ec.avisos.some((x) => x.includes('más cerca que la encía')),
                detalle: ec ? `${ec.aprueba ? 'la aprueba' : 'no la aprueba'} · concavidad máx ${ec.medido.base?.concavidad_max_mm ?? '—'} mm · por unidad ${JSON.stringify(ec.medido.base?.por_unidad)} · falta ${JSON.stringify(ec.medido.base?.falta_mm)} · ${ec.avisos.join(' ')}` : (rc.ok ? '' : rc.error) });
            setLienzo({ url: archivoDelMotor(pilares[0].arc.archivo), vivo: { posiciones: mas.t.posiciones, indices: mas.t.indices, version: 1 }, oclusal: pilares[0].cor.oclusal ?? undefined });
        } catch (e) {
            anota({ titulo: 'Error', ok: false, detalle: (e as Error).message });
        } finally {
            setCorriendo(false);
        }
    };

    return (
        <div className="fixed inset-0 bg-app text-body p-6 overflow-auto">
            <h1 className="text-lg font-black">Prueba del puente, de punta a punta</h1>
            <p className="text-[13px] text-muted mt-1">Herramienta interna. Dos pilares del mismo escaneo del banco con el margen verdadero; cotas del arnés, no clínicas.</p>
            <div className="mt-4 flex items-center gap-2">
                <select id="modo-puente" value={modo} onChange={(e) => setModo(e.target.value as 'banco' | 'virtual')} className="h-8 rounded-md bg-surface border border-line px-2 text-[13px]">
                    <option value="banco">banco: un escaneo por pilar</option>
                    <option value="virtual">virtual: una arcada con reborde</option>
                </select>
                <label className="text-[13px] flex items-center gap-1">vueltas<input id="vueltas" type="number" min={1} max={6} value={vueltas} onChange={(e) => setVueltas(Number(e.target.value))} className="w-12 border rounded px-1" /></label>
                <label className="text-[13px] flex items-center gap-1">espesor (mm)<input id="espesor" type="number" step={0.1} min={0.3} value={espesor} onChange={(e) => setEspesor(Number(e.target.value))} className="w-14 border rounded px-1" /></label>
                <label className="text-[13px] flex items-center gap-1">fresa (mm)<input id="fresa" type="number" step={0.1} min={0} value={fresa} onChange={(e) => setFresa(Number(e.target.value))} className="w-14 border rounded px-1" /></label>
                <label className="text-[13px] flex items-center gap-1">conector (mm²)<input id="conector" type="number" step={1} min={5} max={28} value={areaConector} onChange={(e) => setAreaConector(Number(e.target.value))} className="w-14 border rounded px-1" /></label>
                <label className="text-[13px] flex items-center gap-1">+ oclusal (mm)<input id="incremento" type="number" step={0.1} min={0} value={incremento} onChange={(e) => setIncremento(Number(e.target.value))} className="w-14 border rounded px-1" /></label>
                <label className="text-[13px] flex items-center gap-1"><input id="con-encia" type="checkbox" checked={conEncia} onChange={(e) => setConEncia(e.target.checked)} />póntico sobre el reborde</label>
                <input id="paciente-puente" value={pac} onChange={(e) => setPac(e.target.value)} className="h-8 w-16 rounded-md bg-surface border border-line px-2 text-[13px]" />
                <select id="tramo-puente" value={carpeta} onChange={(e) => setCarpeta(e.target.value)} className="h-8 rounded-md bg-surface border border-line px-2 text-[13px]">
                    {['14-15-16', '24-25-26', '14-15-16-17', '14-15-16-17_p14-16-17', '24-25-26-27_p24-26-27', '14-15-16-17_p14-16-17_tc'].map((c) => <option key={c}>{c}</option>)}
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
                <div className="mt-4 max-w-3xl relative h-[420px] rounded-xl overflow-hidden border border-line bg-black">
                    <LienzoCAD url={lienzo.url} piezaViva={lienzo.vivo} ejeOclusal={lienzo.oclusal ?? null} />
                </div>
            )}
        </div>
    );
};
