/**
 * ARMAR EL PUENTE: de los pilares (dos o más, en orden de la arcada) con su corona ya en oclusión al puente fusionado
 * y medido. Entre cada par de pilares contiguos va un tramo de pónticos (ninguno, uno o varios). Lo usan la pantalla de
 * diseño (un puente del caso abierto) y `?pantalla=prueba-puente` (el banco), con la MISMA cadena:
 *
 *   1. el eje del puente = el que menos retiene, medido por el Motor, entre la media de los ejes de los pilares y la búsqueda
 *      común de Apex (`EjeComun`); cada
 *      muñón, cortado por su margen, medido contra ese eje (`retencion_pilar`: una pared que retiene se anota); y la
 *      cáscara de cada pilar POR ESE EJE, fijo (`eje_fijo`: buscar uno que Apex no corrigiera oscilaba, fase 5); el
 *      Motor mide cada sólido contra el margen DE ESE PILAR (los dos pueden estar en la misma arcada);
 *   2. los pónticos de biblioteca en cada hueco (`colocar_ponticos`: con varios, el hueco se reparte por el ancho MD de
 *      cada pieza); si se pide, sobre la encía (`adaptar_a_encia`, con su separación y su fuente) y medidos
 *      (`encia_pontico`); la oclusión de cada uno contra el antagonista y sus dos vecinos del puente;
 *   3. la fusión (`Puente.fusionar`) y la medida (`medir_puente`). Si un conector queda más angosto que el declarado se le
 *      apunta a Apex un área mayor; si se mete en el antagonista, se baja. El mínimo DECLARADO no cambia: contra ése mide
 *      el Motor. Hasta 6 vueltas (secante desde la segunda; con 4, el 14-15 del puente de 4 unidades del 013 quedaba a 32 µm del antagonista).
 *
 * Lo que aprueba lo dice el Motor; acá sólo se encadena y se anota.
 */
import { pedir } from '../../motor';
import type { ContactoPilares, EnciaPontico, OclusionPontico, PilaresUnidos, PuenteMedido, RetencionPilar, SolidoMedido } from '../../motor';
import type { ControladorMargen, PuenteFusionado, Solido } from '../../geometria/pkg/dentalcore_cad_geometria.js';

/** Hueco entre dos pilares contiguos antes de fusionar (ver el paso 1b). */
const HOLGURA_ENTRE_PILARES = {
    mm: 0.3,
    fuente: 'medido en el banco (013, conector 16-17): con menos hueco la fusión deja rendijas que la relajación no cierra',
};

type Rs = typeof import('../../geometria/pkg/dentalcore_cad_geometria.js');
export type PasoPuente = { titulo: string; ok: boolean; detalle: string };

export interface PilarPuente {
    fdi: number;
    /** El margen de Apex de ESTE pilar (un controlador por pilar: el de la pantalla se reusa para el siguiente). */
    ctl: ControladorMargen;
    /** La corona ya en oclusión (STL), sobre la que se arma la cáscara. */
    corona: Uint8Array;
    oclusal: Float32Array;
    /** La malla de la arcada en el Motor. */
    malla: string;
}
export interface PedidoPuente {
    /** Dos o más, en orden de la arcada. */
    pilares: PilarPuente[];
    /** Los pónticos entre el pilar i y el i+1 (uno por par de pilares; vacío = pilares contiguos, coronas ferulizadas). */
    tramos: number[][];
    cotas: { espaciador_mm: number; margen_mm: number; rampa_mm: number; espesor_mm: number; incremento_oclusal_mm?: number; fresa_mm: number; fuente: string };
    conector: { area_mm2: number; fuente: string };
    /** Vueltas de la fusión apuntando al área (6). Menos sólo para probar el agrandado del Motor (`?pantalla=prueba-puente`). */
    vueltas?: number;
    distancias: { antagonista_mm: number; vecino_mm: number; entrada_vecino_mm: number; fuente: string };
    antagonista: string;
    /** El póntico sobre la encía: la arcada (su controlador) y la separación con su fuente. Sin esto queda flotando. */
    encia?: { ctl: ControladorMargen; malla: string; separacion_mm: number; fuente: string };
}
/** `piezas`: cada unidad antes de la fusión (pilares, pilares unidos con el número del primero, pónticos ya ocluidos), para
 *  la encía rosa (`encia_puente`). */
export interface PuenteArmado { f: PuenteFusionado; solidos: Solido[]; medido: PuenteMedido; eje: Float32Array; conectores: number[]; piezas: { fdi: number; posiciones: number[]; indices: number[] }[] }

export const um = (x?: number | null) => `${(1000 * (x ?? 0)).toFixed(0)} µm`;
const ternas = (a: ArrayLike<number>) => Array.from({ length: a.length / 3 }, (_, i) => [a[3 * i], a[3 * i + 1], a[3 * i + 2]]);
const ang = (u: ArrayLike<number>, v: ArrayLike<number>) => (Math.acos(Math.min(1, (u[0] * v[0] + u[1] * v[1] + u[2] * v[2]) / (Math.hypot(u[0], u[1], u[2]) * Math.hypot(v[0], v[1], v[2])))) * 180) / Math.PI;

// Si el PUENTE unido no aprueba con el eje elegido (no un pilar: eso se resuelve adentro), se arma de nuevo con el
// siguiente candidato que no se probó. En 012 (11/12) el eje de los muñones dejaba los pilares bien pero el puente unido a
// 349 µm en un punto junto al 16. Si ninguno aprueba, queda el primero (no aprobado: la pantalla lo muestra así).
export async function armarPuente(rs: Rs, p: PedidoPuente, anota: (x: PasoPuente) => boolean): Promise<PuenteArmado | null> {
    const saltear: number[] = [];
    let primero: PuenteArmado | null = null;
    for (;;) {
        const r = await armarConEje(rs, p, anota, saltear);
        if (!r) return primero;
        if (r.armado.medido.aprueba) {
            if (primero) { primero.f.free(); primero.solidos.forEach((x) => x.free()); }
            return r.armado;
        }
        if (primero) { r.armado.f.free(); r.armado.solidos.forEach((x) => x.free()); } else primero = r.armado;
        if (!r.quedan) return primero;
        saltear.push(...r.probados);
        anota({ titulo: `El puente con ${r.nombre} no aprueba: se arma de nuevo con el siguiente eje`, ok: true,
            detalle: r.armado.medido.avisos.join(' ') });
    }
}

async function armarConEje(rs: Rs, p: PedidoPuente, anota: (x: PasoPuente) => boolean, saltear: number[]):
    Promise<{ armado: PuenteArmado; probados: number[]; quedan: boolean; nombre: string } | null> {
    const { pilares, cotas, conector, tramos } = p;
    if (pilares.length < 2 || tramos.length !== pilares.length - 1) {
        anota({ titulo: 'Plan del puente', ok: false, detalle: `${pilares.length} pilares piden ${pilares.length - 1} tramos de pónticos, llegaron ${tramos.length}` });
        return null;
    }
    const cascara = (x: PilarPuente, e: Float32Array, fijo: boolean) => rs.generar_solido(x.ctl, x.corona, e,
        cotas.espaciador_mm, cotas.margen_mm, cotas.rampa_mm, cotas.espesor_mm, cotas.fresa_mm, fijo, cotas.fuente);

    // `conEspesor` falso: el espesor de ESTE pilar lo mide el puente fusionado (ver el paso 1b)
    const medirPilar = async (x: PilarPuente, s: Solido, titulo: string, conEspesor = true) => {
        const rm = await pedir<SolidoMedido>('medir_solido', {
            malla: x.malla, margen: ternas(x.ctl.curva()), posiciones: Array.from(s.posiciones), indices: Array.from(s.indices), oclusal: Array.from(eje),
            espaciador_mm: cotas.espaciador_mm, rampa_mm: cotas.rampa_mm, fuente: cotas.fuente,
            externos: Array.from(s.externos), espesor_minimo_mm: conEspesor ? cotas.espesor_mm : 0,
            espesor_incremento_oclusal_mm: conEspesor ? cotas.incremento_oclusal_mm ?? 0 : 0,
            auditoria: { valida_para_produccion: s.valida, aviso: s.aviso, eje_corregido: s.eje_corregido },
        });
        const g = rm.ok ? rm.resultado : null;
        return anota({ titulo, ok: !!g?.aprueba,
            detalle: g ? `cemento real ${um(g.cemento?.mediana_mm)} · cierre al margen ${um(g.cierre_margen?.max_mm)} (p95 ${um(g.cierre_margen?.p95_mm)}) · ${conEspesor ? `espesor mín ${um(g.espesor?.min_mm)} (${g.espesor?.bajo_minimo ?? '?'} bajo ${um(cotas.espesor_mm)})` : 'espesor: se mide en el puente fusionado'} · antagonista ${um(g.antagonista?.penetracion_max_mm)} · penetración ${(g.penetracion_pct ?? 0).toFixed(2)} % · estanca ${g.estanca ? 'sí' : 'no'} · rendijas ${g.rendijas ?? '?'} (${g.rendijas_en_margen ?? '?'} en el margen${g.rendijas_donde ? `; lejos: ${g.rendijas_donde.intrados} intradós, ${g.rendijas_donde.oclusal} oclusal, ${g.rendijas_donde.axial} paredes` : ''}) · muñón expuesto en ${s.expuestos} zonas (${um(s.penetracion_mm)}) · auditoría ${s.valida ? 'apta' : 'NO apta: ' + s.aviso}${g.aprueba ? '' : ' · ' + g.avisos.join(' ')}` : (rm as { ok: false; error: string }).error });
    };

    // 1. eje común y cáscaras
    const propios: number[][] = [];
    for (const x of pilares) {
        try {
            const s0 = cascara(x, x.oclusal, false);
            propios.push(Array.from(s0.eje));
            s0.free();
        } catch (e) {
            anota({ titulo: `Eje de inserción del pilar ${x.fdi}`, ok: false, detalle: (e as Error).message });
            return null;
        }
    }
    const s_ = [0, 1, 2].map((k) => propios.reduce((a, e) => a + e[k], 0));
    const n = Math.hypot(s_[0], s_[1], s_[2]);
    const media = new Float32Array(s_.map((v) => v / n));
    const divergencia = Math.max(...propios.flatMap((a, i) => propios.slice(i + 1).map((b) => ang(a, b))));
    // Dos candidatos: la media de los ejes de los pilares y el eje común de Apex (`EjeComun`, busca el que menos
    // voladizos y paredes retentivas deja en todos a la vez). No se confía en ninguno: el Motor mide cada muñón contra
    // cada eje (`retencion_pilar`) y gana el que menos sectores retentivos deja; empate → el más cerca de los pilares.
    const candidatos: { nombre: string; eje: Float32Array }[] = [{ nombre: 'media de los pilares', eje: media }];
    try {
        const ec = new rs.EjeComun();
        pilares.forEach((x) => ec.agregar(x.ctl));
        const r = ec.calcular(media);
        ec.free();
        candidatos.push({ nombre: `búsqueda de Apex (${r[3]} voladizos)`, eje: new Float32Array([r[0], r[1], r[2]]) });
    } catch (e) {
        anota({ titulo: 'Eje común de Apex', ok: false, detalle: `no corrió (${(e as Error).message}); queda la media` });
    }
    // el tercero, desde los MUÑONES (`eje_comun_munones`): el que menos área retentiva deja sumando todos. En 013 y en los
    // dos del 015, arrancando a 6 o 10° del eje con que se tallaron, vuelve a él (0,0–0,2°) con 0 sectores retentivos en
    // los nueve pilares; los dos de arriba dejaban 2 en 015 24-26-27 (11/12)
    {
        const re = await pedir<{ aprueba: boolean; avisos: string[]; eje?: number[]; giro_grados?: number }>('eje_comun_munones', {
            pilares: pilares.map((x) => ({ malla: x.malla, margen: ternas(x.ctl.curva()), fdi: x.fdi })), eje: Array.from(media) });
        if (re.ok && re.resultado.eje) candidatos.push({ nombre: `desde los muñones (${re.resultado.giro_grados?.toFixed(1)}° de la media)`, eje: new Float32Array(re.resultado.eje) });
        else anota({ titulo: 'Eje común desde los muñones', ok: false, detalle: re.ok ? re.resultado.avisos.join(' ') : re.error });
    }
    const medidas: { retentivos: number; peor: number; filas: { fdi: number; g: RetencionPilar | null; error?: string }[] }[] = [];
    for (const c of candidatos) {
        const filas = [];
        for (const x of pilares) {
            const rr = await pedir<RetencionPilar>('retencion_pilar', { malla: x.malla, margen: ternas(x.ctl.curva()), eje: Array.from(c.eje), fdi: x.fdi });
            filas.push({ fdi: x.fdi, g: rr.ok ? rr.resultado : null, error: rr.ok ? undefined : rr.error });
        }
        medidas.push({ filas, retentivos: filas.reduce((a, f) => a + (f.g?.conicidad?.retentivos ?? 999), 0),
            peor: Math.min(...filas.map((f) => f.g?.conicidad?.min_grados ?? -99)) });
    }
    // un pilar que no se pudo medir contra un eje no cuenta como bueno: ese eje pierde, y se dice por qué
    const sinMedir = (i: number) => medidas[i].filas.filter((f) => !f.g?.conicidad).map((f) => `pilar ${f.fdi} sin medir (${(f.g?.avisos[0] ?? f.error ?? '').slice(0, 120)})`).join('; ');
    let k = 0;
    // empate en sectores retentivos → el más cerca de los ejes propios de los pilares (la corona de biblioteca se tuerce
    // menos), no el de pared más convergente: en 012 (11/12) ganaba así el de los muñones (7,2° contra 5,7° de la media)
    // y el puente unido quedaba a 486 µm junto al 16; con la media aprobaba (597 µm). Con la pared más convergente ganaba
    // también el de Apex en 015 14-16-17, y la cáscara del 14 no asentaba
    const desvio = (i: number) => Math.max(...propios.map((e) => ang(candidatos[i].eje, e)));
    medidas.forEach((m, i) => { if (m.retentivos < medidas[k].retentivos || (m.retentivos === medidas[k].retentivos && desvio(i) < desvio(k))) k = i; });
    let eje = candidatos[k].eje;
    anota({ titulo: 'Eje de inserción común (fijo)', ok: true,
        detalle: `los ejes de los pilares difieren hasta ${divergencia.toFixed(1)}° · ${candidatos.map((c, i) => `${c.nombre}: ${sinMedir(i) || `${medidas[i].retentivos} sectores retentivos, pared que menos converge ${medidas[i].peor.toFixed(1)}°, hasta ${desvio(i).toFixed(1)}° de un pilar`}`).join(' · ')}`
            + ` · queda ${candidatos[k].nombre}${candidatos.length > 1 ? ` (entre los dos hay ${ang(candidatos[0].eje, candidatos[1].eje).toFixed(1)}°)` : ''}, a ${propios.map((e) => ang(eje, e).toFixed(1) + '°').join(' / ')} de cada pilar` });
    // 1a. cada muñón (cortado por su margen) contra ese eje: una pared que se abre hacia oclusal retiene y el puente no
    // entra sin bloquearla. No corta la cadena (la cáscara bloquea la retención y el resto se mide igual); queda anotado.
    for (const { fdi, g, error } of medidas[k].filas) {
        const c = g?.conicidad;
        anota({ titulo: `Muñón del pilar ${fdi} contra el eje común`, ok: !!g?.aprueba,
            detalle: g ? (c ? `la pared que menos converge ${c.min_grados.toFixed(1)}° (mediana ${c.mediana_grados.toFixed(1)}°, ${c.sectores} sectores, ${c.retentivos} retentivos, ${c.alto_medido_mm.toFixed(1)} mm medidos) · ${g.referencia}` : '')
                + (g.avisos.length ? ` · ${g.avisos.join(' ')}` : '') : error ?? '' });
    }
    const solidos: Solido[] = [];
    const liberar = () => solidos.forEach((s) => s.free());
    // La conicidad del muñón no alcanza para elegir: en 015 (14-16-17, 11/12) los dos candidatos dejaban 0 sectores
    // retentivos, ganó el de Apex por la pared más convergente y con él la cáscara del 14 no asentaba (el muñón penetraba
    // el 2,5 % de los puntos). Si con el eje elegido un pilar no aprueba, se arman todos con el otro candidato; si con
    // ninguno, no hay puente.
    const orden = [k, ...candidatos.map((_, i) => i).filter((i) => i !== k)].filter((i) => !saltear.includes(i));
    if (!orden.length) return null;
    let usado = 0;
    for (const [j, ci] of orden.entries()) {
        usado = j;
        const conNombre = j > 0 || saltear.length > 0;
        eje = candidatos[ci].eje;
        let falla = 0;
        for (const x of pilares) {
            let s: Solido;
            try {
                // reforzada de entrada: el espesor del material es de cada pilar, y el puente no lo vuelve a medir
                const s0 = cascara(x, eje, true);
                s = s0.reforzar_espesor(cotas.incremento_oclusal_mm ?? 0);   // por zona, como la corona: + el incremento en el tercio oclusal
                s0.free();
            } catch (e) {
                anota({ titulo: `Cáscara del pilar ${x.fdi}${conNombre ? ` (${candidatos[ci].nombre})` : ''}`, ok: false, detalle: (e as Error).message });
                falla = x.fdi;
                break;
            }
            solidos.push(s);
            // ya reforzado, lo juzga el Motor (cierre, espesor, penetración, estanca, auditoría): si un pilar no sirve como
            // corona, tampoco como pilar
            if (!await medirPilar(x, s, `Sólido del pilar ${x.fdi} (reforzado${conNombre ? `, ${candidatos[ci].nombre}` : ''}), medido`)) { falla = x.fdi; break; }
        }
        if (!falla) break;
        liberar(); solidos.length = 0;
        if (j === orden.length - 1) return null;
        anota({ titulo: `Eje común: con ${candidatos[ci].nombre} el pilar ${falla} no aprueba`, ok: true,
            detalle: `se arman los pilares con ${candidatos[orden[j + 1]].nombre} (a ${propios.map((e) => ang(candidatos[orden[j + 1]].eje, e).toFixed(1) + '°').join(' / ')} de cada pilar)` });
    }

    // 1b. pilares contiguos (sin pónticos entre ellos): cada corona se diseñó contra el MUÑÓN del otro, no contra su corona,
    // y las dos cáscaras se solapan; la fusión de Apex no une volúmenes que se meten uno en el otro (deja rendijas). El de
    // la derecha se lleva a contacto con el de la izquierda sin tocar su intradós, y se vuelve a medir (espesor).
    // No a contacto justo: a HOLGURA_ENTRE_PILARES. Es una cota de construcción (el hueco lo cierra el conector), no
    // clínica, y sale de lo medido en 013 (pilares 14-16-17, conector 16-17) con la relajación de costuras de la fusión:
    // a 0 mm quedan 5 rendijas con 24 pasadas y 4 con 64 (no converge), a 0,1 mm 2, a 0,3 mm ninguna y el conector
    // mide 10,8 mm² (declarado 9). Un solo caso: docs/general-deuda.md.
    // 1c. lo que el contacto no pudo separar (el solape cae en la rampa, que no se toca: 013 virtual con 1,0 mm, 16-17
    // siguen 390 µm metidos) se UNE en el Motor (`unir_pilares`, unión booleana): la fusión de Apex no une volúmenes
    // metidos uno en otro (cae a vóxeles y movía los tres intradós 158–612 µm). El grupo entra a la fusión como una sola
    // unidad y su conector se mide aparte, como cualquier otro.
    type Grupo = { pos: Float32Array; ind: Uint32Array; ext: Uint8Array; conectores: number[][] };
    const grupos = new Map<number, Grupo>(), unidoConAnterior: boolean[] = [];
    const inicioGrupo = (k: number) => { while (unidoConAnterior[k]) k--; return k; };
    for (let k = 0; k < pilares.length - 1; k++) {
        if (tramos[k].length) continue;
        const a = solidos[k], b = solidos[k + 1], x = pilares[k + 1];
        const rc = await pedir<ContactoPilares>('contacto_pilares', {
            posiciones: Array.from(b.posiciones), indices: Array.from(b.indices), externos: Array.from(b.externos),
            margen: ternas(x.ctl.curva()), eje: Array.from(eje), vecino: { posiciones: Array.from(a.posiciones), indices: Array.from(a.indices) },
            vecino_mm: HOLGURA_ENTRE_PILARES.mm, entrada_vecino_mm: p.distancias.entrada_vecino_mm,
            antagonista: p.antagonista, antagonista_mm: p.distancias.antagonista_mm,
            // junto al margen, la franja que armó la cáscara de Apex es su rampa: ésa es la que no se toca
            zona_protegida_mm: cotas.rampa_mm,
            fuente: `${HOLGURA_ENTRE_PILARES.fuente}; antagonista: ${p.distancias.fuente}`,
        });
        const c = rc.ok ? rc.resultado : null;
        let nuevo: Solido | null = null;
        try {
            if (c?.posiciones) nuevo = b.con_posiciones(new Float32Array(c.posiciones));
        } catch (e) {
            anota({ titulo: `Contacto entre los pilares ${pilares[k].fdi} y ${x.fdi}`, ok: false, detalle: (e as Error).message });
            liberar(); return null;
        }
        if (!anota({ titulo: `Contacto entre los pilares ${pilares[k].fdi} y ${x.fdi} (el ${x.fdi} contra el ${pilares[k].fdi}, intradós fijo)`, ok: !!c?.aprueba && !!nuevo,
            detalle: c ? `se metían ${um(c.solape_antes_mm)} → ${um(c.solape_despues_mm)} · movido hasta ${um(c.medidas?.desplazamiento_max_mm)} en ${c.medidas?.area_movida_mm2 ?? '?'} mm² · intradós ${um(c.medidas?.intrados_movido_max_mm)}${c.avisos.length ? ' · ' + c.avisos.join(' ') : ''}` : (rc as { ok: false; error: string }).error })) { nuevo?.free(); liberar(); return null; }
        if ((c!.solape_despues_mm ?? 0) > 0.01) {
            // siguen metidos: el corrimiento no sirvió (013 virtual: 390 → 390 µm moviendo 2 mm en 43 mm², y esos
            // pliegues tiraban la fusión a vóxeles). Se descarta y se une el pilar TAL COMO SE MIDIÓ en el paso 1.
            nuevo!.free();
            const ini = inicioGrupo(k), g = grupos.get(ini);
            const plano = (m: { posiciones: Float32Array; indices: Uint32Array; externos: Uint8Array }) => ({ posiciones: Array.from(m.posiciones), indices: Array.from(m.indices), externos: Array.from(m.externos) });
            const ru = await pedir<PilaresUnidos>('unir_pilares', {
                a: g ? { posiciones: Array.from(g.pos), indices: Array.from(g.ind), externos: Array.from(g.ext) } : plano(a), b: plano(b), fresa_mm: p.cotas.fresa_mm,
            });
            const u = ru.ok ? ru.resultado : null;
            if (!anota({ titulo: `Pilares ${pilares[ini].fdi}${ini < k ? `–${pilares[k].fdi}` : ''} y ${x.fdi} unidos (siguen metidos ${um(c!.solape_despues_mm)} dentro de la rampa)`, ok: !!u?.aprueba,
                detalle: u ? `solape ${u.solape_mm3.toFixed(2)} mm³ · recortado del hueco del muñón vecino ${u.recortado_mm3?.toFixed(2) ?? '—'} mm³ · pedazos ${u.pedazos ?? '—'}${u.migas?.descartadas ? ` (descartadas ${u.migas.descartadas} migas más chicas que la fresa de ${u.migas.fresa_mm} mm: ${u.migas.mm3.map((v) => v.toFixed(4)).join(', ')} mm³)` : ''} · vértices coincidentes separados ${u.separados?.vertices ?? '—'} (hasta ${um(u.separados?.max_mm)}) · intradós movido ${(u.intrados ?? []).map((i) => um(i.movido_max_mm)).join(' / ')} · estanca ${u.estanca ? 'sí' : 'no'}${u.avisos.length ? ' · ' + u.avisos.join(' ') : ''}` : (ru as { ok: false; error: string }).error })) { liberar(); return null; }
            grupos.set(ini, { pos: new Float32Array(u!.posiciones!), ind: new Uint32Array(u!.indices!), ext: new Uint8Array(u!.externos!),
                conectores: [...(g?.conectores ?? []), [pilares[k].fdi, x.fdi, ...u!.conector!.centro, ...u!.conector!.eje, conector.area_mm2]] });
            unidoConAnterior[k + 1] = true;
            continue;
        }
        b.free();
        solidos[k + 1] = nuevo!;
        // la pared que se corrió mira al vecino y queda dentro del conector al fusionar: su espesor se mide en el puente
        // fusionado (`medir_puente`), no acá (013 virtual, 16-17 con 1,0 mm: acá 894 µm en 62 puntos)
        if (!await medirPilar(x, nuevo!, `Sólido del pilar ${x.fdi} después del contacto, medido`, false)) { liberar(); return null; }
    }

    // 2. los pónticos, hueco por hueco; las unidades del puente en orden de la arcada
    type Unidad = { fdi: number; pilar: Solido | null; unido?: Grupo; pos: Float32Array; ind: Uint32Array; anillo: Float32Array | null };
    const unidades: Unidad[] = [];
    for (let k = 0; k < pilares.length; k++) {
        const g = grupos.get(k);
        if (g) unidades.push({ fdi: pilares[k].fdi, pilar: null, unido: g, pos: g.pos, ind: g.ind, anillo: null });
        else if (!unidoConAnterior[k]) unidades.push({ fdi: pilares[k].fdi, pilar: solidos[k], pos: solidos[k].posiciones, ind: solidos[k].indices, anillo: null });
        if (k === pilares.length - 1 || !tramos[k].length) continue;
        let pons;
        try {
            pons = rs.colocar_ponticos(new Int32Array(tramos[k]), solidos[k], solidos[k + 1], eje);
        } catch (e) {
            anota({ titulo: `Póntico(s) ${tramos[k].join(', ')}`, ok: false, detalle: (e as Error).message });
            liberar();
            return null;
        }
        for (let q = 0; q < pons.length; q++) {
            const pon = pons[q], fdi = tramos[k][q];
            anota({ titulo: `Póntico ${fdi} de biblioteca, en el hueco`, ok: true, detalle: `su tramo ${pon.hueco_mm.toFixed(2)} mm · la pieza medía ${pon.md_biblioteca_mm.toFixed(2)} mm${pon.md_biblioteca_mm > pon.hueco_mm ? ' (comprimida para entrar)' : ''}` });
            if (p.encia) {
                try {
                    pon.adaptar_a_encia(p.encia.ctl, eje, p.encia.separacion_mm, p.encia.fuente);
                } catch (e) {
                    anota({ titulo: `Póntico ${fdi} sobre la encía`, ok: false, detalle: (e as Error).message });
                    pons.forEach((x) => x.free()); liberar();
                    return null;
                }
                const re = await pedir<EnciaPontico>('encia_pontico', {
                    encia: p.encia.malla, posiciones: Array.from(pon.posiciones), indices: Array.from(pon.indices), anillo: Array.from(pon.anillo),
                    eje: Array.from(eje), hueco_mm: pon.hueco_mm, separacion_mm: p.encia.separacion_mm, fuente: p.encia.fuente,
                });
                const me = re.ok ? re.resultado : null;
                anota({ titulo: `Póntico ${fdi} sobre la encía (separación pedida ${p.encia.separacion_mm.toFixed(2)} mm)`, ok: !!me?.aprueba,
                    detalle: me?.medidas ? `base: mediana ${me.medidas.separacion_mediana_mm?.toFixed(3)} mm, p10 ${me.medidas.separacion_p10_mm?.toFixed(3)} · adentro de la encía ${me.medidas.adentro_pct?.toFixed(1)} % (máx ${um(me.medidas.penetracion_max_mm)})${me.avisos.length ? ' · ' + me.avisos.join(' ') : ''}` : (re.ok ? re.resultado.avisos.join(' ') : re.error) });
            }
            unidades.push({ fdi, pilar: null, pos: pon.posiciones, ind: pon.indices, anillo: pon.anillo });
        }
        pons.forEach((x) => x.free());
    }
    // la oclusión de cada póntico, de izquierda a derecha, contra el antagonista y sus dos vecinos (ya ajustados los de antes)
    for (let k = 0; k < unidades.length; k++) {
        const u = unidades[k];
        if (u.pilar || !u.anillo) continue;
        const vecinos = [unidades[k - 1], unidades[k + 1]].map((x) => ({ posiciones: Array.from(x.pos), indices: Array.from(x.ind) }));
        const rp = await pedir<OclusionPontico>('oclusion_pontico', {
            antagonista: p.antagonista, posiciones: Array.from(u.pos), indices: Array.from(u.ind), anillo: Array.from(u.anillo),
            eje: Array.from(eje), pilares: vecinos, ...p.distancias,
        });
        const op = rp.ok ? rp.resultado : null;
        const ob_ = op?.medidas?.obstaculos ?? {};
        if (!anota({ titulo: `Oclusión del póntico ${u.fdi} (antagonista + sus dos vecinos)`, ok: !!op?.posiciones && (op.contraprueba_antagonista?.penetracion_max_mm ?? 1) <= 0.02,
            detalle: op?.medidas ? Object.entries(ob_).map(([k_, o]) => `${k_}: ${um(o.hueco_min_antes_mm)} → ${um(o.hueco_min_mm)}`).join(' · ') + ` · contraprueba antagonista ${um(op.contraprueba_antagonista?.penetracion_max_mm)}` : (rp.ok ? rp.resultado.avisos.join(' ') : rp.error) })) { liberar(); return null; }
        u.pos = new Float32Array(op!.posiciones!);
    }

    // 3. fusión y medida
    const pu = new rs.Puente();
    for (const u of unidades) {
        if (u.unido) pu.pilar_unido(u.fdi, u.unido.pos, u.unido.ind, u.unido.ext);
        else if (u.pilar) pu.pilar(u.fdi, u.pilar);
        else pu.pontico(u.fdi, u.pos, u.ind);
    }
    // los conectores de los pilares unidos: no los arma la fusión (ya están unidos), se miden igual que los otros
    const conectoresUnidos = [...grupos.values()].flatMap((g) => g.conectores.flat());
    const nc = unidades.length - 1;
    const areas = new Float32Array(nc).fill(conector.area_mm2);
    const bajar = new Float32Array(nc);
    const historia: ({ apuntada: number; medida: number } | null)[] = Array(nc).fill(null);
    const medir = (fu: PuenteFusionado, con: number[], agrandar = false) => pedir<PuenteMedido>('medir_puente', {
        posiciones: Array.from(fu.posiciones), indices: Array.from(fu.indices), conectores: con, antagonista: p.antagonista,
        pilares_fdi: p.pilares.map((x) => x.fdi),
        espesor_minimo_mm: cotas.espesor_mm, espesor_incremento_oclusal_mm: cotas.incremento_oclusal_mm ?? 0, rampa_mm: cotas.rampa_mm, oclusal: Array.from(eje),
        pilares: solidos.map((s) => ({ posiciones: Array.from(s.posiciones), externos: Array.from(s.externos), indices: Array.from(s.indices) })),
        // con la arcada de trabajo: lo que el agrandado agrega hacia gingival se mide contra la encía
        ...(agrandar ? { agrandar_conectores: true, externos: Array.from(fu.externos), encia: p.pilares[0].malla } : {}),
    });
    let f: PuenteFusionado | null = null, g: PuenteMedido | null = null, conectores: number[] = [];
    for (let vuelta = 1; vuelta <= (p.vueltas ?? 6); vuelta++) {
        f?.free();
        try {
            f = pu.fusionar(areas, bajar, eje, conector.fuente);
        } catch (e) {
            anota({ titulo: 'Fusión', ok: false, detalle: (e as Error).message });
            pu.free(); liberar();
            return null;
        }
        conectores = [...Array.from(f.conectores).map((x, i) => (i % 9 === 8 ? conector.area_mm2 : x)), ...conectoresUnidos];
        const rmp = await medir(f, conectores);
        g = rmp.ok ? rmp.resultado : null;
        if (!g) { anota({ titulo: 'Medida del puente', ok: false, detalle: (rmp as { ok: false; error: string }).error }); f.free(); pu.free(); liberar(); return null; }
        const intactos = (g.intrados ?? []).every((x) => (x.movido_max_mm ?? 1) <= 0.005);
        // las vueltas sólo mueven los conectores que arma la fusión (los primeros nc); los de pilares unidos, el agrandado
        const propios = (g.conectores ?? []).slice(0, nc);
        const altos = propios.map((c) => c.antagonista_mm ?? 0);
        anota({ titulo: `Fusión ${vuelta} (apuntando ${Array.from(areas).map((a) => a.toFixed(2)).join(' / ')} mm², bajando ${Array.from(bajar).map((b) => b.toFixed(2)).join(' / ')} mm) y medida`,
            ok: !!g.estanco && intactos && (g.conectores ?? []).every((c) => !c.cortado),
            detalle: `${f.indices.length / 3} triángulos${f.por_voxeles ? ` · FUSIÓN POR VÓXELES (la topológica no cerró — ${f.motivo_voxeles} —: superficie externa remallada)` : ` · fusión topológica (tras relajar quedan ${f.plegadas_tras_relajar[0]} plegadas, ${f.plegadas_tras_relajar[1]} tocan el intradós, ${f.plegadas_tras_relajar[2]} vecinos fijos)`} · estanco ${g.estanco ? 'sí' : 'no'} · conectores ${(g.conectores ?? []).map((c) => `${c.par.join('-')} ${c.minima_mm2?.toFixed(1)} mm² (declarado ${c.declarada_mm2}), antagonista ${um(c.antagonista_mm)}, rendijas ${c.rendijas?.nuevas ?? '?'} de la fusión + ${c.rendijas?.de_pilares ?? '?'} de los pilares`).join(' · ')} · intradós movido ${(g.intrados ?? []).map((x) => um(x.movido_max_mm)).join(' / ')} · antagonista total ${um(g.antagonista?.penetracion_max_mm)} · espesor ${g.espesor?.min_mm == null ? '—' : `mín ${um(g.espesor.min_mm)} (${g.espesor.bajo_minimo} bajo ${um(cotas.espesor_mm)})`} · ${g.aprueba ? 'aprueba' : 'NO aprueba: ' + g.avisos.join(' ')}` });
        const angostos = propios.map((c) => (c.minima_mm2 ?? 0) < c.declarada_mm2);
        // sobrado y con rendija nueva: la fusión se pasó; se vuelve hacia el declarado
        const sobrados = propios.map((c, i) => !angostos[i] && !!c.rendijas?.nuevas && areas[i] > c.declarada_mm2 * 1.02);
        if (!altos.some((x) => x > 0.02) && !angostos.some(Boolean) && !sobrados.some(Boolean)) break;
        altos.forEach((x, i) => { if (x > 0.02) bajar[i] = Math.min(2, bajar[i] + x + 0.05); });
        // el área medida responde menos que proporcional a la apuntada: con dos vueltas, secante; con una, proporción
        propios.forEach((c, i) => {
            if (!(angostos[i] || sobrados[i]) || !c.minima_mm2) return;
            const meta = c.declarada_mm2 * 1.02, previo = historia[i];
            const pendiente = previo && areas[i] !== previo.apuntada && (c.minima_mm2 - previo.medida) / (areas[i] - previo.apuntada) > 0
                ? (c.minima_mm2 - previo.medida) / (areas[i] - previo.apuntada) : 0;
            historia[i] = { apuntada: areas[i], medida: c.minima_mm2 };
            areas[i] = Math.max(c.declarada_mm2, Math.min(28, pendiente > 0.05 ? areas[i] + (meta - c.minima_mm2) / pendiente : (areas[i] * meta) / c.minima_mm2));
        });
    }
    pu.free();
    // lo que las vueltas de la fusión no llevaron al área declarada lo agranda el Motor (sin tocar el intradós) y lo
    // vuelve a medir; si no llega, lo dice y el puente no aprueba
    if ((g!.conectores ?? []).some((c) => !c.cortado && (c.minima_mm2 ?? 0) < c.declarada_mm2)) {
        const ra = await medir(f!, conectores, true);
        let detalle = ra.ok ? (ra.resultado.agrandados ?? []).map((x) => x.no_corre ? `${x.par.join('-')}: ${x.no_corre}`
            : `${x.par.join('-')}: ${x.antes_mm2?.toFixed(2)} → ${x.despues_mm2?.toFixed(2) ?? '—'} mm² (movió ${um(x.movido_max_mm)}${x.encia?.despues_mm != null ? `, metido en la encía ${um(x.encia.antes_mm)} → ${um(x.encia.despues_mm)}` : ''})`).join(' · ') : ra.error;
        let ok_ = false;
        if (ra.ok && ra.resultado.posiciones) {
            try {
                const f2 = f!.con_posiciones(new Float32Array(ra.resultado.posiciones));
                f!.free(); f = f2; g = ra.resultado; ok_ = (g.agrandados ?? []).every((x) => !!x.llega);
            } catch (e) { detalle += ` · no se aceptó: ${(e as Error).message}`; }
        }
        anota({ titulo: 'Agrandar los conectores hasta el área declarada', ok: ok_, detalle });
    }
    // el espesor del puente UNIDO: cada pilar llega reforzado, pero la tronera gingival de un conector puede pasar cerca
    // del intradós de un pilar (012, 15-16: 262 µm junto al 16 con 602 en el pilar solo; 11/12). Se refuerza el puente
    // ya fusionado con el mismo `reforzar_espesor` de los pilares (lejos de los márgenes, el intradós quieto) y el Motor
    // lo vuelve a medir entero: espesor, conectores y antagonista
    if ((g!.espesor?.bajo_minimo ?? 0) > 0) {
        const base = f!.para_esculpir(solidos[0], solidos[solidos.length - 1]);
        solidos.slice(1, -1).forEach((s) => f!.sumar_pilar(base, s));
        const r = base.reforzar_espesor(cotas.incremento_oclusal_mm ?? 0);
        base.free();
        let detalle = '', ok_ = false;
        try {
            const f2 = f!.con_posiciones(new Float32Array(r.posiciones));
            const rr = await medir(f2, conectores);
            if (rr.ok) {
                const h = rr.resultado;
                detalle = `espesor mín ${um(g!.espesor?.min_mm)} (${g!.espesor?.bajo_minimo} bajo) → ${um(h.espesor?.min_mm)} (${h.espesor?.bajo_minimo} bajo) · antagonista ${um(h.antagonista?.penetracion_max_mm)} · intradós movido ${(h.intrados ?? []).map((x) => um(x.movido_max_mm)).join(' / ')} · ${h.aprueba ? 'aprueba' : 'NO aprueba: ' + h.avisos.join(' ')}`;
                ok_ = (h.espesor?.bajo_minimo ?? 1) === 0 && (h.intrados ?? []).every((x) => (x.movido_max_mm ?? 1) <= 0.005);
                f!.free(); f = f2; g = h;
            } else { detalle = rr.error; f2.free(); }
        } catch (e) { detalle = `no se aceptó: ${(e as Error).message}`; }
        r.free();
        anota({ titulo: 'Reforzar el espesor del puente unido', ok: ok_, detalle });
    }
    const pen = g!.antagonista?.penetracion_max_mm ?? 1;
    const conectoresOk = (g!.conectores ?? []).every((c) => !c.cortado && (c.minima_mm2 ?? 0) >= c.declarada_mm2 && !c.rendijas?.nuevas);
    anota({ titulo: 'Resultado del puente', ok: pen <= 0.06 && conectoresOk && !!g!.estanco,
        detalle: `${g!.aprueba ? 'el Motor lo aprueba' : 'el Motor NO lo aprueba: ' + g!.avisos.join(' ')} · antagonista ${um(pen)}${pen > 0.02 ? ' (lo que queda se corrige esculpiendo: el Motor no lo aprueba)' : ''} · volumen ${g!.volumen_mm3?.toFixed(0)} mm³` });
    const piezas = unidades.map((u) => ({ fdi: u.fdi, posiciones: Array.from(u.pos), indices: Array.from(u.ind) }));
    return { armado: { f: f!, solidos, medido: g!, eje, conectores, piezas }, probados: orden.slice(0, usado + 1),
        quedan: usado < orden.length - 1, nombre: candidatos[orden[usado]].nombre };
}
