import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { CasoCAD } from './CasoCAD';
import { LienzoCAD } from './LienzoCAD';
import { PanelPasoCAD } from './PanelPasoCAD';
import { colorDistancia, DistanciaConEscala, gradiente, LeyendaMapa, OpcionesCorona, PiezasDeLaArcada } from './OpcionesCorona';
import { BienvenidaCAD, GuiaPaso, RecorridoCAD, TOUR_VISTO } from '../tour/TourCAD';
import { ReportarCAD } from '../comunidad/ReportarCAD';
import { avisarCasoAbierto, EnlaceDentalCore } from '../comunidad/PasateADentalCore';
import type { ModoTour } from '../tour/TourCAD';
import { Experimental, EXPERIMENTAL, TRABAJOS, irA } from '../navegacion/pantallas';
import { EVENTO_BUSCAR, EVENTO_TIPO } from '../navegacion/Buscador';
import type { Progreso } from '../tour/leccionesCad';
import { PASOS, motivoBloqueo } from './pasosCad';
import type { PasoCadId, ResultadoPaso } from './pasosCad';
import { archivoDelMotor, EN_ESCRITORIO, mostrarCarpeta, pedir, subirAlMotor } from '../../motor';
import { geometria } from '../../geometria/geometria';
import type { ControladorMargen, Esculpidor, Solido } from '../../geometria/pkg/dentalcore_cad_geometria.js';
import { armarPuente } from '../puente/armarPuente';
import type { PasoPuente, PilarPuente, PuenteArmado } from '../puente/armarPuente';
import * as THREE from 'three';
import { MATERIALES_FABRICANTE, type MaterialFabricante } from '../solido/materialesFabricante';
import { montajeYRecorridos, PanelArticulador } from '../solido/PanelArticulador';
import type {
    AnclajeDisenado, Articulador, EnciaPuente, Biblioteca, Capacidades, CasoEnviado, EstructuraReducida, PernoMunon, Tallada, Telescopica, Catalogo, TroquelCortado, Corona, MallaAbierta, MapaDistancias, Margen, PiezasArcada, Oclusion, ModeloImprimible, PiezaCaso, PlanUnidades, PreopRegistrado, PuenteMedido, SolidoMedido,
} from '../../motor';

/** Los dientes de cada arcada en orden (los de `Motor/unidades.py`): el póntico es el que queda entre los dos pilares. */
const ARCADAS = [[18, 17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27, 28], [48, 47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37, 38]];
/** El tramo de un puente con estos pilares: todos en la misma arcada, ordenados, y los dientes entre cada par contiguo
 * son pónticos (lo que arma `armarPuente`). Hace falta al menos un póntico; si no, son coronas ferulizadas, no un puente. */
function tramoDelPuente(pilares: number[]): { orden: number[]; tramos: number[][]; ponticos: number[] } | null {
    if (pilares.length < 2) return null;
    for (const arc of ARCADAS) {
        const idx = pilares.map((f) => arc.indexOf(f));
        if (idx.some((i) => i < 0)) continue;
        const orden = [...pilares].sort((a, b) => arc.indexOf(a) - arc.indexOf(b));
        const tramos = orden.slice(0, -1).map((a, k) => arc.slice(arc.indexOf(a) + 1, arc.indexOf(orden[k + 1])));
        const ponticos = tramos.flat();
        return ponticos.length ? { orden, tramos, ponticos } : null;
    }
    return null;
}

/**
 * EL DISEÑADOR DE CORONAS Y CARILLAS.
 *
 * ═══ ES UNA HERRAMIENTA, NO UNA PANTALLA MÁS ═══
 *
 * Vive en `.estudio` y a pantalla completa, como el planificador de implantes: se abre encima
 * de la ficha, se trabaja, se cierra. La identidad separada no es estética — es que el
 * contexto mental es otro y las herramientas de la app no sirven acá.
 *
 * ═══ LA BARRA DE ABAJO, SIEMPRE A LA VISTA ═══
 *
 * Lo habitual es mostrar las validaciones cuando uno las pide. Acá los cuatro números
 * que deciden si la pieza sirve están **siempre a la vista, en todos los pasos**:
 *
 *     presupuesto de error · espesor de pared · fabricabilidad · estanqueidad
 *
 * Es el equivalente en pantalla de lo que el motor ya hace en el portón de `exportar_corona`:
 * la pieza no se entrega con un aviso al costado, porque el aviso se ignora y el archivo se
 * fabrica.
 *
 * ═══ QUÉ ESTÁ PUENTEADO Y QUÉ NO, DICHO EN PANTALLA ═══
 *
 * `PUENTEADOS` es la lista de pasos que hablan de verdad con `Motor/servidor.py`. Los demás
 * no muestran números (`SIN_PUENTE`) y no se pueden confirmar. El cartel de arriba lo cuenta,
 * porque una pantalla que parece conectada y no lo está es peor que una vacía — y se cuenta
 * solo desde esta lista, así que puentear un paso y olvidarse de sacar el cartel no puede pasar.
 */

const PUENTEADOS: PasoCadId[] = ['caso', 'margen', 'corona', 'oclusion', 'solido', 'modelo', 'enviar'];

/** A qué distancia tiene que quedar la corona del antagonista y de cada vecino. Deciden si se puede morder y si
 * impacta comida: van con su fuente (protocolo del laboratorio o lo que pidió el profesional), o el Motor se niega. */
interface DistanciasOclusion { antagonista_um: number; vecino_um: number; entrada_um: number; fuente: string }
const DISTANCIAS_VACIAS: DistanciasOclusion = { antagonista_um: 0, vecino_um: 0, entrada_um: 0, fuente: '' };

function resultadoDeLaOclusion(o: Oclusion | null, hayCorona: boolean, calculando: boolean, error: string | null): ResultadoPaso {
    if (!hayCorona) {
        return { aprueba: false, cotas: [], avisos: ['Todavía no hay corona. La oclusión se ajusta sobre la corona colocada y adaptada.'] };
    }
    if (error) return { aprueba: false, cotas: [], avisos: [error] };
    if (!o) {
        return { aprueba: false, cotas: [], avisos: [calculando ? 'Ajustando los contactos…'
            : 'Cargá las distancias con su fuente y tocá «Ajustar contactos».'] };
    }
    if (!o.medidas) return { aprueba: false, cotas: [], avisos: o.avisos };
    const ob = o.medidas.obstaculos;
    const cp = o.contraprueba_antagonista;
    // una corona NUEVA de la misma arcada que el Motor tomó como vecino fijo de ese lado (en el escaneo ahí hay un muñón)
    const nueva = (lado: string) => o.vecinas_nuevas?.find((x) => x.lado === lado)?.fdi;
    const fila = (k: string, et: string) => {
        const x = ob[k];
        if (!x) return [];
        const pen = x.penetracion_max_mm;
        return [{
            etiqueta: et, valor: pen > 0.005 ? `se mete ${micras(pen)}` : `${x.contacto_mm2.toFixed(1)} mm² en contacto`,
            fuente: `buscado ${micras(x.meta_mm)}; antes ${micras(x.hueco_min_antes_mm)}, queda ${micras(x.hueco_min_mm)}`
                + (x.sombra_mm2 ? ` · ${x.sombra_mm2.toFixed(2)} mm² en la sombra del vecino` : ''),
            estado: (pen > 0.02 ? 'riesgo' : x.contacto_mm2 > 0 ? 'ok' : 'aviso') as 'riesgo' | 'ok' | 'aviso',
        }];
    };
    return {
        aprueba: o.aprueba,
        avisos: o.avisos,
        cotas: [
            ...fila('antagonista', 'Antagonista'),
            ...(cp && cp.penetracion_max_mm !== undefined ? [{ etiqueta: '… contraprueba', valor: micras(cp.penetracion_max_mm),
                fuente: `número de giro sobre la corona ajustada, aparte del ajuste: ${cp.contacto_mm2?.toFixed(1)} mm², ${cp.islas} zonas`,
                estado: (cp.penetracion_max_mm > 0.02 ? 'riesgo' : 'ok') as 'riesgo' | 'ok' }] : []),
            ...(o.enfrentadas ?? []).filter((x) => x.cerca).map((x) => ({ etiqueta: `El ${x.fdi} nuevo de enfrente`,
                valor: x.penetracion_max_mm > 0.005 ? `se mete ${micras(x.penetracion_max_mm)}` : 'sin meterse',
                fuente: `se recorta «${x.modo ?? 'esta'}»; se pisaban ${micras(x.antes_mm ?? 0)}, se acepta que quede ${micras(x.deja_mm ?? 0)}; distancia con signo aparte del ajuste`,
                estado: (x.penetracion_max_mm > (x.deja_mm ?? 0) + 0.02 ? 'riesgo' : x.penetracion_max_mm > 0.02 ? 'aviso' : 'ok') as 'riesgo' | 'aviso' | 'ok' })),
            ...fila('mesial', nueva('mesial') ? `Vecino mesial (el ${nueva('mesial')} nuevo)` : 'Vecino mesial'),
            ...fila('distal', nueva('distal') ? `Vecino distal (el ${nueva('distal')} nuevo)` : 'Vecino distal'),
            ...(o.vecinas_nuevas ?? []).filter((x) => x.lado !== 'mesial' && x.lado !== 'distal').flatMap((x) => fila(x.lado, `El ${x.fdi} nuevo`)),
            { etiqueta: 'Desplazamiento máximo', valor: micras(o.medidas.desplazamiento_max_mm),
              fuente: `${o.medidas.area_movida_mm2.toFixed(0)} mm² movidos; el borde junto al margen no se toca `
                  + `(${micras(o.medidas.banda_protegida_movida_max_mm)})` },
            ...(o.dinamico ? [{ etiqueta: 'Contra los movimientos', valor: o.dinamico.interferencia_despues_mm
                    ? `interferencia ${micras(Math.max(...Object.values(o.dinamico.interferencia_despues_mm)))}` : 'sin contraprueba',
                fuente: o.dinamico.registrado
                    ? `${o.dinamico.poses} poses del movimiento registrado (${o.dinamico.condilos}); antes ${micras(Math.max(...Object.values(o.dinamico.interferencia_antes_mm)))}`
                    : `${o.dinamico.poses} poses del articulador; antes ${micras(Math.max(...Object.values(o.dinamico.interferencia_antes_mm)))}. `
                    + `Montaje: ${o.dinamico.montaje}. Cóndilos: ${o.dinamico.condilos}`,
                estado: ((o.dinamico.interferencia_despues_mm && Math.max(...Object.values(o.dinamico.interferencia_despues_mm)) <= 0.02) ? 'ok' : 'riesgo') as 'ok' | 'riesgo' }] : []),
            { etiqueta: 'Fuente de las distancias', valor: o.objetivos?.fuente ? 'declarada' : '—', fuente: o.objetivos?.fuente },
            ...(o.pendiente?.espesor_minimo ? [{ etiqueta: 'Espesor', valor: 'sin verificar', fuente: 'se mide en «Sólido», sobre la cáscara', estado: 'aviso' as const }] : []),
        ],
    };
}


/** Las cotas del material para la cáscara. Cada una sale del fabricante o de la literatura: va con su fuente. */
// Dos fuentes: el espesor mínimo lo da el fabricante del material; el espaciador, el margen, la rampa y la fresa no
// están en sus instrucciones y los declara el profesional (o el protocolo del laboratorio).
interface MaterialSolido { espaciador_um: number; margen_um: number; rampa_mm: number; espesor_mm: number; incremento_oclusal_mm: number; fresa_mm: number; fuente: string; fuente_espesor: string;
    // la franja junto al margen (opcional): un mínimo propio en la curva que sube hasta el general; sin fuente no viaja
    franja_min_mm?: number; franja_transicion_mm?: number; fuente_franja?: string }
const MATERIAL_VACIO: MaterialSolido = { espaciador_um: 0, margen_um: 0, rampa_mm: 0, espesor_mm: 0, incremento_oclusal_mm: 0, fresa_mm: 0, fuente: '', fuente_espesor: '' };
/** La fuente que recibe la cáscara: las dos o ninguna (vacía, la cáscara se niega y dice por qué). */
const fuenteDelMaterial = (m: MaterialSolido) => m.fuente.trim() && m.fuente_espesor.trim()
    ? `espesor mínimo: ${m.fuente_espesor.trim()} · espaciador, margen, rampa y fresa: ${m.fuente.trim()}` : '';

/** El puente armado (`medir_puente`), tal cual lo midió el Motor: con un puente armado, «Sólido» lo juzga a él. */
function resultadoDelPuente(m: PuenteMedido, pilares: readonly number[]): ResultadoPaso {
    return {
        aprueba: m.aprueba,
        avisos: m.avisos,
        cotas: [
            ...(m.conectores ?? []).map((c) => ({ etiqueta: `Conector ${c.par[0]}-${c.par[1]}, lo más angosto`,
                valor: c.minima_mm2 === undefined ? '—' : `${c.minima_mm2.toFixed(1)} mm²`,
                fuente: `declarado ${c.declarada_mm2} mm²${c.cortado ? ' · CORTADO' : ''}`,
                estado: (c.cortado || (c.minima_mm2 ?? 0) < c.declarada_mm2 ? 'riesgo' : 'ok') as 'riesgo' | 'ok' })),
            ...(m.espesor?.min_mm != null ? [{ etiqueta: 'Espesor, lo más fino', valor: micras(m.espesor.min_mm),
                fuente: `sobre el puente fusionado · mínimo ${micras(m.espesor.declarado_mm)} · ${m.espesor.bajo_minimo} puntos debajo`,
                estado: (m.espesor.bajo_minimo ? 'riesgo' : 'ok') as 'riesgo' | 'ok' }] : []),
            { etiqueta: 'Estanco', valor: m.estanco ? 'sí' : 'no',
              fuente: m.volumen_mm3 ? `${m.volumen_mm3.toFixed(0)} mm³` : 'sin volumen: no se puede fabricar', estado: m.estanco ? 'ok' : 'riesgo' },
            ...(m.antagonista?.penetracion_max_mm !== undefined ? [{ etiqueta: 'Antagonista', valor: micras(m.antagonista.penetracion_max_mm),
                fuente: 'el puente entero contra la arcada de enfrente',
                estado: (m.antagonista.penetracion_max_mm > 0.02 ? 'riesgo' : 'ok') as 'riesgo' | 'ok' }] : []),
            ...(m.intrados ?? []).map((x) => ({ etiqueta: `Intradós del pilar ${pilares[x.pilar - 1] ?? x.pilar}`, valor: x.movido_max_mm === undefined ? '—' : `movido ${micras(x.movido_max_mm)}`,
                fuente: x.no_corre ?? 'la fusión no tiene que tocar el asiento', estado: ((x.movido_max_mm ?? 1) > 0.005 ? 'riesgo' : 'ok') as 'riesgo' | 'ok' })),
        ],
    };
}

function resultadoDelSolido(s: SolidoMedido | null, hayCorona: boolean, calculando: boolean, error: string | null, carilla = false): ResultadoPaso {
    if (!hayCorona) {
        return { aprueba: false, cotas: [], avisos: ['Todavía no hay corona ni margen. El sólido se arma sobre la corona colocada (o, la carilla, sobre el Pre-Op) y el margen.'] };
    }
    if (error) return { aprueba: false, cotas: [], avisos: [error] };
    if (!s) {
        return { aprueba: false, cotas: [], avisos: [calculando ? 'Armando el sólido…'
            : 'Cargá las cotas del material con su fuente y tocá «Generar sólido».'] };
    }
    const c = s.cemento;
    const aud = s.auditoria_apex ?? {};
    return {
        aprueba: s.aprueba,
        avisos: s.avisos,
        cotas: [
            ...(c ? [{ etiqueta: 'Cemento REAL, mediana', valor: micras(c.mediana_mm),
                fuente: `${micras(c.p10_mm)}–${micras(c.p90_mm)} (p10–p90) sobre ${c.puntos} puntos del muñón; declarado ${micras(c.declarado_mm)}`,
                estado: (Math.abs(c.mediana_mm - c.declarado_mm) > 0.02 ? 'aviso' : 'ok') as 'aviso' | 'ok' }] : []),
            { etiqueta: carilla ? 'Tallado adentro de la carilla' : 'Muñón adentro de la corona', valor: `${(s.penetracion_pct ?? 0).toFixed(2)} %`,
              fuente: carilla ? 'puntos de la preparación que penetran el material: la carilla no asienta'
                  : 'puntos del muñón que penetran el material: la corona no asienta',
              estado: (s.penetracion_pct ?? 0) > 0.5 ? 'riesgo' : 'ok' },
            { etiqueta: 'Estanca', valor: s.estanca ? 'sí' : 'no',
              fuente: s.volumen_mm3 ? `${s.volumen_mm3.toFixed(1)} mm³` : 'sin volumen: no se puede fabricar',
              estado: s.estanca ? 'ok' : 'riesgo' },
            ...(s.espesor ? [{ etiqueta: 'Espesor mínimo', valor: micras(s.espesor.min_mm),
                fuente: `lejos del margen, contra ${micras(s.espesor.declarado_mm)} del material${s.espesor.incremento_oclusal_mm ? ` (+${micras(s.espesor.incremento_oclusal_mm)} en el tercio oclusal o incisal)` : ''}; ${s.espesor.bajo_minimo} de ${s.espesor.puntos} puntos por debajo${s.espesor.eje_largo ? `; el tercio incisal cortado por el eje largo de ${s.espesor.eje_largo.origen}` : ''}`,
                estado: (s.espesor.bajo_minimo ? 'riesgo' : 'ok') as 'riesgo' | 'ok' }] : []),
            ...(s.espesor?.franja_margen ? [{ etiqueta: 'Espesor junto al margen', valor: micras(s.espesor.franja_margen.min_mm ?? 0),
                fuente: `desde la rampa hasta ${s.espesor.franja_margen.transicion_mm.toFixed(1).replace('.', ',')} mm de la curva, contra ${micras(s.espesor.franja_margen.minimo_mm)} en el margen que sube hasta el general (${s.espesor.franja_margen.fuente}); ${s.espesor.franja_margen.bajo_minimo} de ${s.espesor.franja_margen.puntos} puntos por debajo`,
                estado: (s.espesor.franja_margen.bajo_minimo ? 'riesgo' : 'ok') as 'riesgo' | 'ok' }] : []),
            ...(s.lugar_corona ? [{ etiqueta: 'Lugar del muñón al antagonista', valor: `${s.lugar_corona.min_mm.toFixed(2)} mm`,
                fuente: `el punto más justo, donde rige el mínimo: el material pide ahí ${s.lugar_corona.pide_mm.toFixed(2)} (cemento más espesor)${s.lugar_corona.puntos_cortos ? `; falta en ${s.lugar_corona.puntos_cortos} puntos` : ''}`,
                estado: (s.lugar_corona.puntos_cortos ? 'aviso' : 'ok') as 'aviso' | 'ok' }] : []),
            ...(s.antagonista?.penetracion_max_mm !== undefined ? [{ etiqueta: 'Antagonista, después de la cáscara',
                valor: s.antagonista.penetracion_max_mm > 0.005 ? `se mete ${micras(s.antagonista.penetracion_max_mm)}` : 'sin penetrar',
                fuente: `el piso de espesor empuja la superficie hacia arriba; ${(s.antagonista.contacto_mm2 ?? 0).toFixed(1)} mm² en contacto`,
                estado: (s.antagonista.penetracion_max_mm > 0.02 ? 'aviso' : 'ok') as 'aviso' | 'ok' }] : []),
            ...(s.cierre_margen ? [{ etiqueta: 'Cierre al margen, máximo', valor: micras(s.cierre_margen.max_mm),
                fuente: `de la curva del margen a la superficie del sólido, cada 0,1 mm; p95 ${micras(s.cierre_margen.p95_mm)}`,
                estado: (s.cierre_margen.max_mm > 0.2 ? 'riesgo' : 'ok') as 'riesgo' | 'ok' }] : []),
            { etiqueta: 'Auditoría de la cáscara', valor: aud.valida_para_produccion === false ? 'no apta' : 'apta',
              fuente: aud.aviso || (aud.eje_corregido ? 'corrigió el eje de inserción para cubrir el muñón' : 'muñón cubierto entero'),
              estado: aud.valida_para_produccion === false ? 'riesgo' : 'ok' },
            { etiqueta: 'Fuente de las cotas', valor: s.fuente_parametros ? 'declarada' : '—', fuente: s.fuente_parametros },
        ],
    };
}

/**
 * Los pasos que todavía no hablan con el Motor NO muestran números. Antes mostraban los de las corridas de prueba
 * (formas sintéticas o la arcada de figshare), en verde y con `aprueba: true`: se podían «confirmar» con datos que
 * no eran del caso (auditoría del 25/10/2026). Un campo vacío se ve; un número prestado, no.
 */
/** Las medidas de la base del modelo: dependen de la impresora y del laboratorio, van con su fuente. */
interface BaseModelo { altura_total_mm: number; altura_minima_base_mm: number; hueco: boolean; espesor_pared_mm: number; drenaje_mm: number; fuente: string; tapar_grandes: boolean }
const BASE_VACIA: BaseModelo = { altura_total_mm: 0, altura_minima_base_mm: 0, hueco: false, espesor_pared_mm: 0, drenaje_mm: 0, fuente: '', tapar_grandes: false };

/** Las cotas del troquel: dependen de la impresora (holgura) y del laboratorio. Con base debajo, van pines. */
interface CotasTroquel {
    holgura_mm: number; dejar_base_mm: number; fuente: string; pin_diametro_mm: number; pin_holgura_mm: number; pin_fuente: string;
    conicidad_grados: number; conicidad_alto_mm: number; dinamica_mm: number; dinamica_desde_mm: number; dinamica_hasta_mm: number;
    zanja_ancho_mm: number; zanja_profundidad_mm: number;
    holgura_vertical_mm: number; repisa_ancho_mm: number; repisa_bajo_cuello_mm: number;
    ranuras: number; ranura_profundidad_mm: number; ranura_alto_mm: number;
    friccion_barras: number; friccion_ancho_mm: number; friccion_holgura_mm: number; friccion_desde_mm: number; friccion_hasta_mm: number;
}
const TROQUEL_VACIO: CotasTroquel = {
    holgura_mm: 0, dejar_base_mm: 0, fuente: '', pin_diametro_mm: 0, pin_holgura_mm: 0, pin_fuente: '',
    conicidad_grados: 0, conicidad_alto_mm: 0, dinamica_mm: 0, dinamica_desde_mm: 0, dinamica_hasta_mm: 10, zanja_ancho_mm: 0, zanja_profundidad_mm: 0,
    holgura_vertical_mm: 0, repisa_ancho_mm: 0, repisa_bajo_cuello_mm: 0, ranuras: 0, ranura_profundidad_mm: 0, ranura_alto_mm: 0,
    friccion_barras: 0, friccion_ancho_mm: 0, friccion_holgura_mm: 0, friccion_desde_mm: 0, friccion_hasta_mm: 0,
};

/** Lo que midió el Motor del troquel, para sumar al resultado del paso. */
function cotasDelTroquel(t: TroquelCortado): ResultadoPaso['cotas'] {
    const i = t.info, p = t.pines, z = t.piezas;
    return [
        ...Object.entries(z ?? {}).filter(([k]) => k.startsWith('troquel')).map(([k, q]) => ({
            etiqueta: k === 'troquel' ? 'Troquel' : `Troquel del ${k.split('_')[1]}`, valor: `${q.componentes} pieza(s)`,
            fuente: `${q.volumen_mm3.toFixed(0)} mm³ · ${q.aristas_borde} aristas de borde`,
            estado: (q.componentes === 1 && !q.aristas_borde ? 'ok' : 'riesgo') as 'ok' | 'riesgo' })),
        ...(t.separaciones ?? []).map((sp) => ({ etiqueta: `Entre troqueles ${sp.troqueles.join(' y ')}`, valor: `${sp.separacion_mm.toFixed(2)} mm`,
            fuente: `pared ${sp.pared_mm.toFixed(2)} mm después de las holguras`, estado: (sp.pared_mm > 0 ? 'ok' : 'riesgo') as 'ok' | 'riesgo' })),
        ...(i ? [{ etiqueta: 'Alojamiento', valor: i.alojamiento_entero ? 'entero' : 'partido', fuente: `${(100 * i.fraccion_suelta).toFixed(2)} % suelto`,
                estado: (i.alojamiento_entero ? 'ok' : 'riesgo') as 'ok' | 'riesgo' },
            { etiqueta: 'Entra de una manera', valor: i.indexa.indexa ? 'sí' : 'no', fuente: `girado coincide ${(100 * i.indexa.coincidencia_al_girar).toFixed(0)} %`,
                estado: (i.indexa.indexa ? 'ok' : 'riesgo') as 'ok' | 'riesgo' },
            { etiqueta: 'Holgura', valor: `${Math.round(i.holgura_mm * 1000)} µm`, fuente: i.fuente },
            ...(i.conicidad_grados ? [{ etiqueta: 'Eje cónico', valor: `${i.conicidad_grados}° por lado`, fuente: `desde el cuello (${i.cuello_mm?.toFixed(1)} mm)` }] : []),
            ...(i.zanja ? [{ etiqueta: 'Zanja', valor: `${i.zanja.ancho_mm} × ${i.zanja.profundidad_mm} mm`, fuente: `${i.zanja.volumen_mm3.toFixed(1)} mm³ sacados por fuera del margen` }] : []),
            ...(i.repisa ? [{ etiqueta: 'Repisa', valor: `asiento ${i.repisa.asiento_mm.toFixed(2)} mm`, fuente: `hombro de ${i.repisa.hombro_mm2.toFixed(1)} mm² a ${i.repisa.bajo_cuello_mm} mm bajo el cuello` }] : []),
            ...(i.friccion ? [{ etiqueta: 'Barras de fricción', valor: `${i.friccion.barras_con_material} de ${i.friccion.barras} · ${i.friccion.ancho_mm} mm`,
                fuente: `hueco ${i.friccion.holgura_pedida_mm} mm entre ${i.friccion.desde_mm} y ${i.friccion.hasta_mm} mm bajo el cuello · ${i.friccion.volumen_mm3.toFixed(1)} mm³`,
                estado: (i.friccion.barras_con_material === i.friccion.barras ? 'ok' : 'riesgo') as 'ok' | 'riesgo' }] : []),
            ...(i.base_bajo_troquel_mm > 0 && i.holgura_vertical_mm != null ? [{ etiqueta: 'Holgura bajo el piso', valor: `${Math.round(i.holgura_vertical_mm * 1000)} µm`, fuente: i.fuente }] : [])] : []),
        ...(p ? [{ etiqueta: 'Pines', valor: `${p.cantidad} · Ø ${p.diametros_mm.join(' / ')} mm`, fuente: `${p.altura_mm} mm de base · ${p.troquel_en_una_pieza ? 'pegados al troquel' : 'SUELTOS'}`,
            estado: (p.troquel_en_una_pieza ? 'ok' : 'riesgo') as 'ok' | 'riesgo' }] : []),
        ...(p?.ranuras ? [{ etiqueta: 'Ranuras del pin', valor: `${p.ranuras.cantidad} × ${p.ranuras.alto_mm} mm`, fuente: `${p.ranuras.profundidad_mm} mm de hondo · ${p.ranuras.volumen_mm3.toFixed(1)} mm³` }] : []),
    ];
}

/** El modelo imprimible, tal cual lo midió el Motor. */
function resultadoDelPerno(p: PernoMunon | null, hayMargen: boolean, calculando: boolean, error: string | null): ResultadoPaso {
    if (!hayMargen) return { aprueba: false, cotas: [], avisos: ['Falta el margen: el perno muñón se arma adentro de la línea de terminación.'] };
    if (error) return { aprueba: false, cotas: [], avisos: [error] };
    if (!p) return { aprueba: false, cotas: [], avisos: [calculando ? 'Armando el perno muñón…' : 'Completá el perno, el muñón y los criterios con su fuente y tocá «Armar perno muñón».'] };
    const m = p.medidas;
    const mm = (x: number | null) => (x == null ? '—' : `${x.toFixed(2)} mm`);
    return {
        aprueba: p.aprueba,
        avisos: p.avisos,
        cotas: [
            { etiqueta: 'Largo del perno', valor: mm(m.largo_perno_mm), fuente: 'desde la altura media del margen hasta la punta' },
            { etiqueta: 'Diámetro del perno', valor: mm(m.diametro_entrada_mm), fuente: `a 1 mm del margen · al fondo ${mm(m.diametro_fondo_mm)}` },
            { etiqueta: 'Muñón', valor: mm(m.alto_munon_mm), fuente: m.convergencia_grados == null ? 'alto desde el margen' : `alto desde el margen · ${m.convergencia_grados.toFixed(1)}° de convergencia medida` },
            { etiqueta: 'Cemento real', valor: micras(m.cemento_minimo_mm), fuente: 'lo más cerca que queda la pieza del diente' },
            { etiqueta: 'Férula, sector más bajo', valor: mm(m.ferula_min_mm), fuente: `cada 10° alrededor del eje · mediana ${mm(m.ferula_mediana_mm)}`,
              estado: (p.avisos.some((a) => a.includes('férula')) ? 'riesgo' : 'ok') as 'riesgo' | 'ok' },
            ...(m.sellado_apical_mm != null ? [{ etiqueta: 'Sellado apical', valor: mm(m.sellado_apical_mm), fuente: 'el largo de la raíz (radiografía) menos el perno',
                estado: (p.avisos.some((a) => a.includes('sellado')) ? 'riesgo' : 'ok') as 'riesgo' | 'ok' }] : []),
            { etiqueta: 'Estanco', valor: m.cerrada && m.piezas === 1 ? 'sí' : 'no', fuente: `${m.piezas} pieza(s) · ${(m.volumen_mm3).toFixed(0)} mm³`,
              estado: (m.cerrada && m.piezas === 1 ? 'ok' : 'riesgo') as 'ok' | 'riesgo' },
        ],
    };
}

/** La corona telescópica, tal cual la midió el Motor. */
function resultadoDeLaTelescopica(t: Telescopica | null, hayMargen: boolean, calculando: boolean, error: string | null): ResultadoPaso {
    if (!hayMargen) return { aprueba: false, cotas: [], avisos: ['Falta el margen: la primaria arranca en la línea de terminación.'] };
    if (error) return { aprueba: false, cotas: [], avisos: [error] };
    if (!t) return { aprueba: false, cotas: [], avisos: [calculando ? 'Armando las dos coronas…' : 'Completá la primaria, la secundaria y los criterios con su fuente y tocá «Armar la telescópica».'] };
    const m = t.medidas;
    const mm = (x: number | null) => (x == null ? '—' : `${x.toFixed(2)} mm`);
    const riesgo = (clave: string) => (t.avisos.some((a) => a.includes(clave)) ? 'riesgo' : 'ok') as 'riesgo' | 'ok';
    return {
        aprueba: t.aprueba,
        avisos: t.avisos,
        cotas: [
            { etiqueta: 'Conicidad de la pared', valor: m.conicidad_grados == null ? '—' : `${m.conicidad_grados.toFixed(1)}°`, fuente: 'por pared, contra el eje de inserción', estado: riesgo('converge') },
            { etiqueta: 'Alto de la pared fresada', valor: mm(m.alto_retentivo_mm), fuente: 'en el sector más bajo, arriba del collar', estado: riesgo('pared fresada') },
            { etiqueta: 'Espesor de la primaria', valor: mm(m.espesor_primaria_pared_mm), fuente: `en la pared · oclusal ${mm(m.espesor_primaria_oclusal_mm)}`, estado: riesgo('pared de la primaria') },
            { etiqueta: 'Cemento real', valor: micras(m.cemento_minimo_mm), fuente: 'lo más cerca que queda la primaria del diente' },
            { etiqueta: 'Espesor de la secundaria', valor: mm(m.espesor_secundaria_mm), fuente: `en la pared · arriba ${mm(m.espesor_secundaria_oclusal_mm)}` },
            { etiqueta: 'Espacio entre las dos', valor: micras(m.espacio_radial_mm ?? 0), fuente: `en la pared · arriba ${micras(m.espacio_oclusal_mm ?? 0)}` },
            { etiqueta: 'Escalón contra el collar', valor: mm(m.escalon_mm), fuente: 'positivo: la secundaria queda adentro; negativo: sobresale', estado: riesgo('sobresale') },
            { etiqueta: 'Estancas', valor: m.cerradas ? 'sí' : 'no', fuente: `${m.volumen_primaria_mm3.toFixed(0)} y ${m.volumen_secundaria_mm3.toFixed(0)} mm³`,
              estado: (m.cerradas ? 'ok' : 'riesgo') as 'ok' | 'riesgo' },
        ],
    };
}

function resultadoDelModelo(m: ModeloImprimible | null, hayArcada: boolean, calculando: boolean, error: string | null): ResultadoPaso {
    if (!hayArcada) return { aprueba: false, cotas: [], avisos: ['Todavía no hay arcada abierta.'] };
    if (error) return { aprueba: false, cotas: [], avisos: [error] };
    if (!m) return { aprueba: false, cotas: [], avisos: [calculando ? 'Armando el modelo…' : 'Cargá las medidas de la base con su fuente y tocá «Armar modelo».'] };
    const v = m.validacion, i = m.info;
    return {
        aprueba: m.aprueba,
        avisos: m.avisos,
        cotas: [
            ...(v ? [{ etiqueta: 'Estanco', valor: !v.aristas_borde && !v.aristas_no_manifold ? 'sí' : 'no',
                fuente: `${v.aristas_borde} aristas de borde, ${v.aristas_no_manifold} no-manifold (validar_malla)`,
                estado: (!v.aristas_borde && !v.aristas_no_manifold ? 'ok' : 'riesgo') as 'ok' | 'riesgo' },
                { etiqueta: 'Piezas', valor: String(v.componentes), fuente: 'se imprime una sola', estado: (v.componentes === 1 ? 'ok' : 'riesgo') as 'ok' | 'riesgo' }] : []),
            ...(i ? [{ etiqueta: 'Base', valor: `${i.altura_base_mm.toFixed(1)} mm`, fuente: `total ${i.altura_total_mm} mm sobre un escaneo de ${i.alto_escaneo_mm.toFixed(1)} mm · grilla ${i.paso_mm} mm` },
                { etiqueta: 'Volumen', valor: `${((i.hueco ? i.volumen_hueco_mm3 ?? 0 : i.volumen_macizo_mm3) / 1000).toFixed(1)} cm³`,
                  fuente: i.hueco ? `hueco: ${i.ahorro_pct} % menos que macizo · ${i.drenajes_perforados} drenajes en ${i.bolsas_de_cavidad} bolsas` : 'macizo' }] : []),
            { etiqueta: 'Agujeros tapados', valor: String(m.agujeros_tapados ?? 0), fuente: 'del escaneo, con abanico plano (hasta 200 aristas)',
              estado: ((m.agujeros_tapados ?? 0) ? 'aviso' : 'ok') as 'aviso' | 'ok' },
            ...(m.agujeros_grandes?.length ? [{ etiqueta: 'Agujeros grandes tapados', valor: String(m.agujeros_grandes.length),
                fuente: m.agujeros_grandes.map((g) => `${g.area_mm2} mm² inventados`).join(' · '), estado: 'aviso' as const }] : []),
            ...(m.arriba ? [{ etiqueta: 'Arriba', valor: m.arriba.de_donde.includes('confirmado') ? 'confirmado' : 'sin confirmar', fuente: m.arriba.de_donde }] : []),
            { etiqueta: 'Fuente de la base', valor: i?.fuente ? 'declarada' : '—', fuente: i?.fuente ?? '' },
        ],
    };
}

/** Lo que el pedido lleva además de la malla: el material de la lista del Motor; color y detalle, texto libre. */
interface PedidoLab { material: string; color: string; detalle_material: string }

/** Lo de la pantalla de una pieza guardada (varias coronas a la vez): lo que hace falta para volver a ella. Lo del Motor
 *  lo guarda el Motor; los archivos son las copias por pieza que escribió al guardarla. */
interface FotoPieza {
    margen: Margen | null; clics: [number, number, number][]; corona: Corona | null; oclusion: Oclusion | null;
    solido: SolidoMedido | null; forma: string; cuspides: number; giro: number | null;
    contactos: { mesial?: number[]; distal?: number[] }; listos: PasoCadId[];
}

/** El caso para el laboratorio, tal cual lo escribió el Motor. */
function resultadoDelEnvio(c: CasoEnviado | null, enviando: boolean, error: string | null): ResultadoPaso {
    if (error) return { aprueba: false, cotas: [], avisos: [error] };
    if (!c) return { aprueba: false, cotas: [], avisos: [enviando ? 'Armando el caso…' : 'Elegí el material del pedido y tocá «Armar el caso».'] };
    return {
        aprueba: c.aprueba,
        avisos: c.avisos,
        cotas: c.aprueba ? [
            { etiqueta: 'Carpeta', valor: c.destino?.split('/').pop() ?? '—', fuente: c.destino ?? '' },
            { etiqueta: 'Archivos', valor: String(c.archivos?.length ?? 0), fuente: (c.archivos ?? []).join(' · ') },
            { etiqueta: 'Restauración', valor: `${c.triangulos ?? '—'} triángulos`,
              fuente: c.volumen_mm3 != null ? `${c.volumen_mm3.toFixed(1)} mm³ · la malla que midió «Sólido»` : 'la malla que midió «Sólido»' },
        ] : [],
    };
}

/** La barra de abajo: los criterios del portón, con lo que miden «Sólido» y «Enviar». Vacíos hasta entonces. Con un
 *  puente armado manda SU medida (`medir_puente`): es lo que sale por «Enviar», no la corona del último pilar. */
function porton(s: SolidoMedido | null, env: CasoEnviado | null, p: PuenteMedido | null = null): { t: string; v: string; d: string; ok: boolean | null }[] {
    if (p) {
        const pe = p.espesor;
        return [
            env?.presupuesto_mm != null
                ? { t: 'Presupuesto', v: micras(env.presupuesto_mm), ok: true, d: 'Lo entregado contra lo que midió el puente, leyendo de vuelta el STL escrito: sólo el redondeo.' }
                : { t: 'Presupuesto', v: '—', d: 'Lo entregado contra lo diseñado. Se mide en «Enviar», al escribir el caso.', ok: null },
            pe?.min_mm != null ? { t: 'Pared mínima', v: micras(pe.min_mm), ok: pe.bajo_minimo === 0,
                  d: `El puente fusionado contra los ${micras(pe.declarado_mm)} del material; ${pe.bajo_minimo} puntos por debajo.` }
              : { t: 'Pared mínima', v: '—', d: pe?.no_corre ?? 'Espesor del puente: se mide al armarlo.', ok: null },
            { t: 'Fresable', v: '—', d: 'Material que la fresa no puede sacar del intradós. Todavía no se calcula.', ok: null },
            p.estanco !== undefined ? { t: 'Estanca', v: p.estanco ? 'sí' : 'no', ok: p.estanco, d: 'El puente fusionado: 0 aristas de borde, 0 no-manifold.' }
              : { t: 'Estanca', v: '—', d: 'Se mide al armar el puente.', ok: null },
        ];
    }
    const e = s?.espesor;
    return [
        env?.presupuesto_mm != null
            ? { t: 'Presupuesto', v: micras(env.presupuesto_mm), ok: true, d: 'Lo entregado contra lo que midió «Sólido», leyendo de vuelta el STL escrito: sólo el redondeo.' }
            : { t: 'Presupuesto', v: '—', d: 'Lo entregado contra lo diseñado. Se mide en «Enviar», al escribir el caso.', ok: null },
        e ? { t: 'Pared mínima', v: micras(e.min_mm), ok: e.bajo_minimo === 0,
              d: `Lejos del margen, contra los ${micras(e.declarado_mm)} del material; ${e.bajo_minimo} puntos por debajo.` }
          : { t: 'Pared mínima', v: '—', d: 'Espesor mínimo contra el del material. Se calcula en «Sólido».', ok: null },
        { t: 'Fresable', v: '—', d: 'Material que la fresa no puede sacar del intradós. Todavía no se calcula.', ok: null },
        s?.estanca !== undefined ? { t: 'Estanca', v: s.estanca ? 'sí' : 'no', ok: s.estanca, d: '0 aristas de borde, 0 no-manifold: lo que un laminador o una fresadora puede leer.' }
          : { t: 'Estanca', v: '—', d: '0 aristas de borde, 0 no-manifold. Se calcula en «Sólido».', ok: null },
    ];
}

const CORONA_DEMO = '/coronas/corona_16.drc';
/** Cuánto inclina el eje de la carilla cada toque de flecha. No es una cota clínica: es el paso de la herramienta. */
const PASO_EJE = 2;
/** Cuánto se levanta el troquel en la vista para mirarlo afuera del alojamiento. Sólo la vista: no es una medida. */
const SEPARACION_TROQUEL_MM = 10;

/** El tono de cada paso (RGB, para `--tono`): sólo decora el ícono. Lejos del verde, el ámbar y el rojo, que son estado. */
const TONO: Record<string, string> = {
    caso: '14 165 233', margen: '139 92 246', corona: '37 99 235', oclusion: '6 182 212',
    solido: '99 102 241', modelo: '219 39 119', enviar: '13 61 158',
};

/**
 * El catálogo, leído como resultado de paso. **No se reescribe ningún texto del módulo**: los
 * avisos por archivo se muestran al lado del archivo, y acá van sólo las cuentas y el aviso
 * general que devuelve `catalogar`.
 */
function resultadoDelCaso(c: Catalogo | null): ResultadoPaso | null {
    if (!c) return null;
    const propuestas = c.identificadas.filter((p) => p.origen === 'propuesta');
    const sinResolver = c.sin_identificar.length + c.ambiguedades.length;
    return {
        aprueba: sinResolver === 0,
        esPropuesta: propuestas.length > 0,
        avisos: c.aviso ? [c.aviso] : [],
        cotas: [
            { etiqueta: 'Identificadas', valor: String(c.identificadas.length),
              fuente: 'piezas_caso.catalogar', estado: 'ok' },
            { etiqueta: 'Propuestas por geometría', valor: String(propuestas.length),
              fuente: 'el nombre no dijo nada; la geometría sugirió',
              estado: propuestas.length ? 'aviso' : 'ok' },
            { etiqueta: 'Sin identificar', valor: String(c.sin_identificar.length),
              fuente: 'piezas_caso.catalogar',
              estado: c.sin_identificar.length ? 'riesgo' : 'ok' },
            { etiqueta: 'Ambigüedades', valor: String(c.ambiguedades.length),
              fuente: 'dos archivos para el mismo lugar; no se elige',
              estado: c.ambiguedades.length ? 'riesgo' : 'ok' },
            { etiqueta: 'Geometría contrastada', valor: c.veto_corrido ? 'sí' : 'no',
              fuente: c.veto_corrido ? 'se midió cada malla y se contrastó contra el nombre'
                  : undefined,
              estado: c.veto_corrido ? 'ok' : 'aviso' },
        ],
    };
}

/** Un número con su unidad, en castellano: 0,103 mm sale como «103 µm». */
const micras = (mm: number) => `${(mm * 1000).toLocaleString('es-AR', {
    maximumFractionDigits: mm * 1000 < 10 ? 1 : 0 })} µm`;

/**
 * El margen, leído como resultado de paso. Los avisos son los que compone el Motor con sus
 * propios umbrales —`TOLERANCIA_MM`, `AVISO_CORRIMIENTO_MM`—; acá no se reescribe ninguno.
 */
function resultadoDelMargen(
    g: Margen | null, clics: number, hayMalla: boolean, calculando: boolean,
): ResultadoPaso {
    const apex = g?.procedencia?.metodo === 'apex';
    if (!hayMalla) {
        return { aprueba: false, cotas: [], avisos: [
            'No hay ninguna malla abierta. Volvé a «Caso» y elegí el archivo sobre el que se '
            + 'traza el margen: la curva es una geodésica sobre esa superficie, así que sin '
            + 'superficie no hay curva.'] };
    }
    if (!g) {
        return {
            aprueba: false, cotas: [],
            avisos: [calculando ? 'Calculando la curva…'
                : `Marcá los puntos de terminación haciendo clic sobre la malla. Van ${clics}; `
                  + 'con tres ya se puede cerrar la curva.'],
        };
    }
    if (!g.separacion) {
        // Un clic quedó lejos de todo vértice y el Motor no engancha a ciegas. El aviso es
        // suyo; lo que agrega la pantalla es dónde: el anclaje culpable va pintado en rojo.
        return {
            aprueba: false, avisos: g.avisos,
            cotas: g.distancia_mm === undefined ? [] : [
                { etiqueta: `Anclaje ${(g.clic_rechazado ?? 0) + 1}, marcado en rojo`,
                  valor: `${g.distancia_mm.toFixed(2)} mm del vértice más cercano`,
                  fuente: 'por encima de 1 mm no se engancha: sería inventar otro punto',
                  estado: 'riesgo' },
            ],
        };
    }
    const s = g.separacion;
    const c = g.suavizado?.corrimiento_max_mm;
    return {
        aprueba: g.aprueba,
        avisos: g.avisos,
        cotas: [
            { etiqueta: 'Se despega de la malla', valor: micras(s.max_mm),
              fuente: 'medido contra el triángulo más cercano, no contra el vértice',
              estado: s.dentro_tolerancia ? 'ok' : 'riesgo' },
            { etiqueta: 'Largo', valor: `${(g.largo_mm ?? 0).toFixed(1)} mm`,
              fuente: apex ? 'spline de Apex DentalCraft (Catmull-Rom cerrada, proyectada a la superficie)'
                  : 'EdgeFlipGeodesicSolver / geometry-central' },
            { etiqueta: 'Anclajes', valor: String(g.anclajes.length),
              fuente: 'puestos a mano sobre la malla' },
            apex
                ? { etiqueta: 'Anclajes a la superficie', valor: micras(g.enganche_max_mm ?? 0),
                    fuente: 'cada clic se proyecta a la malla (con imán, a la cresta cervical cercana)',
                    estado: (g.enganche_max_mm ?? 0) > 0.2 ? 'aviso' : 'ok' }
                : { etiqueta: 'Se movieron al enganchar', valor: micras(g.enganche_max_mm ?? 0),
                    fuente: 'del clic al vértice más cercano; por encima de 1 mm no se engancha',
                    estado: (g.enganche_max_mm ?? 0) > 0.2 ? 'aviso' : 'ok' },
            ...(apex ? [] : [{ etiqueta: 'Corrimiento del suavizado',
              valor: c === undefined ? '—' : micras(c),
              fuente: c === undefined ? undefined
                  : 'Taubin λ=0,5 μ=−0,53; mide el temblor del trazo, no el suavizado',
              estado: (g.suavizado?.aviso_corrimiento ? 'aviso' : 'ok') as 'aviso' | 'ok' }]),
            { etiqueta: 'Quiebre máximo', valor: `${(g.quiebre?.max ?? 0).toFixed(0)}°`,
              fuente: 'remuestreado cada 0,5 mm: punto a punto sólo mide el zigzag de las aristas' },
            { etiqueta: 'Se cruza', valor: g.autocruces ? `${g.autocruces} ${g.autocruces > 1 ? 'veces' : 'vez'}` : 'no',
              fuente: 'vista desde su eje; rulos de menos de 1 mm no cuentan (festoneado visto de canto)',
              estado: g.autocruces ? 'riesgo' : 'ok' },
        ],
    };
}

/** La corona, leída como resultado de paso. Los avisos son los del Motor. */
function resultadoDeLaCorona(
    c: Corona | null, hayMargen: boolean, calculando: boolean, hayAntagonista = true,
): ResultadoPaso {
    if (!hayMargen) {
        return { aprueba: false, cotas: [], avisos: [
            'Todavía no hay margen confirmado. La corona se coloca sobre la curva de '
            + 'terminación: sin ella no hay dónde ponerla ni de qué tamaño.'] };
    }
    // sin la arcada de enfrente la corona no se pide (es lo único que dice hacia dónde es oclusal): antes el cartel
    // quedaba vacío (demo de implantes sin inferior, 11/12)
    if (!c && !hayAntagonista) return { aprueba: false, cotas: [], avisos: [
        'Falta la arcada de enfrente: es lo único que dice hacia dónde es oclusal y hasta dónde llega la corona. '
        + 'Agregala en «Caso» (escaneo del antagonista o un registro de mordida con las dos arcadas).'] };
    if (!c) return { aprueba: false, cotas: [], avisos: [calculando ? 'Colocando…' : ''] };
    if (c.escala === undefined) return { aprueba: false, cotas: [], avisos: c.avisos };
    return {
        aprueba: c.aprueba,
        avisos: c.avisos,
        cotas: [
            { etiqueta: 'Pieza', valor: String(c.fdi),
              fuente: (c.fdi ?? 0) > 30 ? 'biblioteca LXT (inferior, 31–48; uso libre, cedida por un colega)' : 'biblioteca propia, coronas FDI 11–27' },
            c.escalas
                ? { etiqueta: 'Escala MD · VL · OG', valor: `×${c.escalas.md.toFixed(2)} · ×${c.escalas.vl.toFixed(2)} · ×${c.escalas.og.toFixed(2)}`,
                    fuente: 'MD por los contactos de los vecinos, VL por el margen, OG hasta el antagonista. El OG va contra '
                        + 'el alto de la pieza de biblioteca, que es más alta que una corona clínica: ×0,5 no es una corona chata' }
                : { etiqueta: 'Escala', valor: `×${(c.escala).toFixed(2)}`, fuente: 'media de las escalas por eje' },
            { etiqueta: 'Ajuste cervical, máximo', valor: micras(c.ajuste_cervical_mm ?? 0),
              fuente: `contra ${micras(c.ajuste_cervical_antes_mm ?? 0)} antes de adaptar`,
              estado: (c.ajuste_cervical_mm ?? 1) > 0.2 ? 'riesgo' : 'ok' },
            { etiqueta: '… p95 y medio',
              valor: `${micras(c.ajuste_cervical_p95_mm ?? 0)} · `
                  + `${micras(c.ajuste_cervical_medio_mm ?? 0)}`,
              fuente: `sobre ${c.sectores_medidos} de 72 sectores con pared a la altura del `
                  + 'margen; el máximo suele ser un sector suelto' },
            { etiqueta: 'Oclusal tocada', valor: micras(c.desplazamiento_oclusal_mm ?? 0),
              fuente: 'la adaptación es sólo cervical: la anatomía oclusal no depende de dónde '
                  + 'termina la preparación',
              estado: (c.desplazamiento_oclusal_mm ?? 1) <= 0.01 ? 'ok' : 'riesgo' },
            { etiqueta: 'Giro declarado',
              valor: c.giro_declarado ? `${c.giro_grados}°` : 'no',
              fuente: c.giro_declarado ? 'lo eligió una persona' : undefined,
              estado: c.giro_declarado ? 'ok' : 'aviso' },
        ],
    };
}

interface Props { onCerrar?: () => void }

/** Qué hace cada herramienta de esculpir (el `title` de su botón). */
const TITULO_ESCULPIR: Record<string, string> = {
    '0': 'Agrega material bajo el pincel (Shift: quita)',
    '1': 'Quita material bajo el pincel sin bajar del espesor mínimo (Shift: agrega)',
    '2': 'Suaviza sin tocar el intradós ni bajar del espesor mínimo (Shift: aplana)',
    '3': 'Lleva la superficie al plano medio del pincel, sin pasarlo: para nivelar una faceta o un contacto',
    '4': 'Rellena una muesca o un hueco hasta el plano del borde sano que lo rodea, sin abultar alrededor',
    '5': 'Punta de cuchillo: talla un surco en V, para marcar fisuras y surcos (usalo con radio chico)',
    '6': 'Más triángulos bajo el pincel, sin cambiar la forma: para agregar o tallar mucho en un lugar (Ctrl con Agregar hace lo mismo)',
    morph: 'Toma la superficie y la arrastra (Shift: sólo a lo largo de la normal)',
    disco: 'Un disco de corte: clic sobre la cara (la proximal, por ejemplo) y después profundidad, inclinación y radio',
    tirar: 'Pintá lo que se mueve y lo que queda quieto, y después tirá: la banda elástica acompaña en degradé',
    mover: 'Mueve, gira y escala la anatomía con el borde junto al margen fijo',
    zonas: 'Sube o baja las cúspides, la fosa y el ecuador',
};

export const PantallaCAD: React.FC<Props> = ({ onCerrar }) => {
    const [activo, setActivo] = useState<PasoCadId>('caso');
    const [reportando, setReportando] = useState(false);
    const [listos, setListos] = useState<Set<PasoCadId>>(new Set());
    // El tour se ofrece solo la primera vez; después vuelve con el botón «Guía».
    const [tour, setTour] = useState<ModoTour>(() => (localStorage.getItem(TOUR_VISTO) ? null : 'bienvenida'));
    const cambiarTour = (m: ModoTour) => { localStorage.setItem(TOUR_VISTO, '1'); setTour(m); };

    const [capacidades, setCapacidades] = useState<Capacidades | null>(null);
    const [motorCaido, setMotorCaido] = useState<string | null>(null);
    // La carpeta se recuerda: en desarrollo se escribe la misma ruta veinte veces por día.
    const [carpeta, setCarpeta] = useState(() => localStorage.getItem('cad.carpeta') ?? '');
    // el tema del estudio: claro de día, oscuro para el gabinete con luz baja; se recuerda entre sesiones
    const [oscuro, setOscuro] = useState(() => localStorage.getItem('cad.tema') === 'oscuro');
    // El panel del paso plegado (queda la pastilla) y dónde cae el centro del hueco entre paneles: ahí centra la cámara.
    const [pasoPlegado, setPasoPlegado] = useState(() => { try { return !!localStorage.getItem('cad.panel-plegado'); } catch { return false; } });
    const zonaLibre = useRef<HTMLDivElement>(null);
    const [centroVista, setCentroVista] = useState<[number, number]>([0, 0]);
    useEffect(() => {
        const z = zonaLibre.current;
        if (!z) return;
        const medir = () => {
            const r = z.getBoundingClientRect();
            const c: [number, number] = [Math.round(r.left + r.width / 2 - innerWidth / 2), Math.round(r.top + r.height / 2 - innerHeight / 2)];
            setCentroVista((v) => (v[0] === c[0] && v[1] === c[1] ? v : c));
        };
        medir();
        const ro = new ResizeObserver(medir);
        ro.observe(z);
        addEventListener('resize', medir);
        return () => { ro.disconnect(); removeEventListener('resize', medir); };
    }, []);
    useEffect(() => { localStorage.setItem('cad.tema', oscuro ? 'oscuro' : 'claro'); }, [oscuro]);
    const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
    const [errorCaso, setErrorCaso] = useState<string | null>(null);
    const [leyendo, setLeyendo] = useState(false);
    const [abierta, setAbierta] = useState<PiezaCaso | null>(null);
    useEffect(() => { avisarCasoAbierto(!!abierta); return () => avisarCasoAbierto(false); }, [!!abierta]); // eslint-disable-line react-hooks/exhaustive-deps
    const [malla, setMalla] = useState<MallaAbierta | null>(null);
    const [clics, setClics] = useState<[number, number, number][]>([]);
    /** El margen que trae el proyecto de otro CAD para el escaneo abierto: se valida igual que uno trazado a mano;
     *  en cuanto se marcan anclajes, manda lo marcado. */
    const [margenProyecto, setMargenProyecto] = useState<{ archivo: string; puntos: number[][] } | null>(null);
    const [margen, setMargen] = useState<Margen | null>(null);
    const [trazando, setTrazando] = useState(false);
    const [errorMargen, setErrorMargen] = useState<string | null>(null);
    // El método de la curva. Apex por defecto: medido en el banco de 98 preparaciones (docs/general-apex.md, fase 1),
    // su spline sobre la superficie da menos de la mitad de error que la geodésica. La geodésica queda para comparar.
    const [metodo, setMetodo] = useState<'apex' | 'geodesica'>('apex');
    /** El controlador de Apex sobre la malla de trabajo abierta, y para qué malla es (cambia al abrir otra). */
    const controlador = useRef<{ malla: string; c: ControladorMargen } | null>(null);
    const [controladorListo, setControladorListo] = useState<string | null>(null);
    const [biblioteca, setBiblioteca] = useState<Biblioteca | null>(null);
    const [fdi, setFdi] = useState(16);
    // `null` es «nadie lo declaró», y no es lo mismo que 0: con el giro equivocado las
    // cúspides caen donde no van, así que un 0 por defecto sería elegir por el profesional.
    const [giro, setGiro] = useState<number | null>(null);
    // la forma de la biblioteca (`formas` del manifiesto); vacía = la de siempre
    const [forma, setForma] = useState('');
    // la profundidad de las cúspides (1 = la de la biblioteca); sólo premolares y molares (`relieve_cuspides`)
    const [cuspides, setCuspides] = useState(1);
    const [corona, setCorona] = useState<Corona | null>(null);
    const antagonistaCargado = useRef(new Set<string>());
    // la copia para VER de cada antagonista abierto (ruta → .drc): el lienzo lo dibuja desde «Corona»
    const [antagonistaVista, setAntagonistaVista] = useState<Record<string, string>>({});
    const [colocando, setColocando] = useState(false);
    // LOS CONTACTOS MARCADOS A MANO: mandan sobre los deducidos. Con los dientes soldados en el contacto el escaneo no
    // tiene cara proximal y el Motor no lo encuentra (012_21); se marcan con un clic sobre el vecino.
    const [contactosMano, setContactosMano] = useState<{ mesial?: number[]; distal?: number[] }>({});
    const [marcandoContacto, setMarcandoContacto] = useState<'mesial' | 'distal' | null>(null);
    // lo declarado a mano es de ESTA pieza sobre ESTE margen: el giro del 14 no es el del 16
    // (al abrir una pieza guardada vuelve lo suyo: `restaurado` lo trae, una vez)
    const restaurado = useRef<{ giro: number | null; contactos: { mesial?: number[]; distal?: number[] } } | null>(null);
    useEffect(() => {
        const r = restaurado.current;
        restaurado.current = null;
        setContactosMano(r?.contactos ?? {}); setMarcandoContacto(null); setGiro(r?.giro ?? null);
    }, [malla, margen, fdi]);
    // EL SÓLIDO: la cáscara de Apex sobre la corona, medida por el Motor. El material se recuerda en esta computadora.
    // los materiales de Apex, como borrador: se cargan sin fuente (Apex no la da) y la cáscara se niega hasta declararla
    const [presets, setPresets] = useState<{ nombre: string; espaciador_mm: number; margen_mm: number; rampa_mm: number;
        espesor_mm: number; espesor_carilla_mm: number; fresa_mm: number; conector_mm2: number; descripcion: string }[]>([]);
    useEffect(() => { void geometria().then((rs) => setPresets(JSON.parse(rs.materiales_apex()))); }, []);
    const [material, setMaterial] = useState<MaterialSolido>(() => {
        try { return { ...MATERIAL_VACIO, ...JSON.parse(localStorage.getItem('cad.material') ?? '{}') }; } catch { return MATERIAL_VACIO; }
    });
    useEffect(() => { try { localStorage.setItem('cad.material', JSON.stringify(material)); } catch { /* sin almacenamiento */ } }, [material]);
    // LA OCLUSIÓN: la corona llevada a contacto con el antagonista y los vecinos. Las distancias se recuerdan.
    const [distancias, setDistancias] = useState<DistanciasOclusion>(() => {
        try { return { ...DISTANCIAS_VACIAS, ...JSON.parse(localStorage.getItem('cad.oclusion') ?? '{}') }; } catch { return DISTANCIAS_VACIAS; }
    });
    useEffect(() => { try { localStorage.setItem('cad.oclusion', JSON.stringify(distancias)); } catch { /* sin almacenamiento */ } }, [distancias]);
    const [oclusion, setOclusion] = useState<Oclusion | null>(null);
    // EL MAPA DE DISTANCIAS en «Corona» y «Oclusión»: lo mide el Motor (`mapa_distancias`, la misma distancia con signo
    // del ajuste de contactos) sobre la corona que se está mirando; acá sólo se pinta. Prendido o no, se recuerda.
    const [verMapa, setVerMapa] = useState(() => localStorage.getItem('cad.mapa-distancias') === '1');
    useEffect(() => { try { localStorage.setItem('cad.mapa-distancias', verMapa ? '1' : '0'); } catch { /* sin almacenamiento */ } }, [verMapa]);
    const [mapa, setMapa] = useState<{ r: MapaDistancias; vivo: { posiciones: Float32Array; indices: Uint32Array; version: number; colores: Float32Array } } | null>(null);
    const [midiendoMapa, setMidiendoMapa] = useState(false);
    const [errorMapa, setErrorMapa] = useState<string | null>(null);
    // VARIAS CORONAS A LA VEZ: el Motor guarda lo de cada pieza (`piezas`); la pantalla, lo suyo de cada una para volver
    const [piezasArcada, setPiezasArcada] = useState<PiezasArcada | null>(null);
    const [errorPiezas, setErrorPiezas] = useState<string | null>(null);
    const [cambiandoPieza, setCambiandoPieza] = useState(false);
    const fotos = useRef(new Map<number, FotoPieza>());
    const clicsRestaurados = useRef<[number, number, number][] | null>(null);
    const [ajustando, setAjustando] = useState(false);
    // ajustar también contra los movimientos del articulador (los valores son los del panel «Articulador virtual»)
    const [conMovimientos, setConMovimientos] = useState(false);
    // el movimiento registrado del paciente (archivo de un registrador): si está, reemplaza al articulador
    const [registro, setRegistro] = useState<{ nombre: string; texto: string } | null>(null);
    // con una corona nueva en la arcada de enfrente: quién se recorta (el Motor la toma sola si ya se ajustó)
    const [modoEnfrentadas, setModoEnfrentadas] = useState<'esta' | 'mitad' | 'la otra'>('esta');
    // el lado donde va un póntico (pilar de puente): no hay vecino que tocar, aunque del otro lado del hueco haya algo
    const [sinVecino, setSinVecino] = useState<'' | 'mesial' | 'distal'>('');
    const [errorOclusion, setErrorOclusion] = useState<string | null>(null);
    const [solido, setSolido] = useState<SolidoMedido | null>(null);
    // qué se diseña sobre la pieza de «Oclusión»: la corona (cáscara de Apex) o la carilla (`Geometria/src/carilla.rs`)
    const [tipo, setTipo] = useState<'corona' | 'carilla' | 'incrustacion' | 'onlay' | 'perno' | 'telescopica'>(() => {
        const t = new URLSearchParams(location.search).get('tipo');
        return t === 'carilla' || t === 'incrustacion' || t === 'onlay' || t === 'perno' || t === 'telescopica' ? t : 'corona';
    });
    const tipoAhora = useRef(tipo);
    tipoAhora.current = tipo;
    // el buscador (⌘K) elige el tipo desde cualquier pantalla
    useEffect(() => {
        const elegir = (e: Event) => {
            const k = (e as CustomEvent).detail;
            if (k !== tipoAhora.current) { setTipo(k); setSolido(null); setErrorSolido(null); }
        };
        window.addEventListener(EVENTO_TIPO, elegir);
        return () => window.removeEventListener(EVENTO_TIPO, elegir);
    }, []);
    // LA ESTRUCTURA PARA ESTRATIFICAR (`reducir_corona`): anatómica (se fresa entera), reducida (la anatómica menos lo
    // que ocupa la cerámica de recubrimiento) o cofia (cáscara pareja del espesor mínimo). La reducción y el máximo de
    // la capa son del fabricante de la cerámica: van con su fuente.
    const [estructura, setEstructura] = useState<'anatomica' | 'reducida' | 'cofia'>('anatomica');
    const [reduccion, setReduccion] = useState<{ mm: number; fuente: string; capa_max_mm: number; fuente_capa: string }>(
        { mm: 1.0, fuente: '', capa_max_mm: 0, fuente_capa: '' });
    const [errorEstructura, setErrorEstructura] = useState<string | null>(null);
    // EL PROVISORIO CÁSCARA: el diente todavía sin tallar; el Motor lo talla en la computadora con las reducciones
    // declaradas (con fuente) y la cáscara de Apex se arma sobre ese muñón. Lo medido viene del Motor
    const [provisorio, setProvisorio] = useState({ activo: false, copiar: true, axial: 1.0, oclusal: 1.5, conv: 10, fuente: '' });
    const [tallada, setTallada] = useState<Tallada | null>(null);
    // EL PERNO MUÑÓN (`perno_munon`): el conducto menos el cemento y el muñón arriba, adentro del margen. El cemento, el
    // muñón y los criterios clínicos (férula, sellado apical) van con su fuente; el largo de la raíz, de la radiografía
    const [pernoCfg, setPernoCfg] = useState({ cemento: 0.05, fuenteCem: '', alto: 5, conv: 8, retiro: 1.0, fuenteMun: '',
        ferula: 1.5, sellado: 4, fuenteCrit: '', raiz: '' });
    const [perno, setPerno] = useState<PernoMunon | null>(null);
    const [errorPerno, setErrorPerno] = useState<string | null>(null);
    const [armandoPerno, setArmandoPerno] = useState(false);
    // LA CORONA TELESCÓPICA (`telescopica`): la primaria (collar + pared fresada con conicidad) y la secundaria encima.
    // Cada parte con su fuente; los criterios (espesor, alto, conicidad por material) también
    const [teleCfg, setTeleCfg] = useState({ cemento: 0.03, alto: 6, conic: 2, collar: 0.5, hombro: 0.45, fuentePri: '',
        radial: 0.03, oclusal: 0.05, espesor: 0.4, fuenteSec: '', espMin: 0.3, altoMin: 4, conicMin: 1, conicMax: 4, fuenteCrit: '' });
    const [tele, setTele] = useState<Telescopica | null>(null);
    /** EJE COMÚN de las telescópicas de un mismo removible: cada pilar armado se anota (malla, margen y su eje propio) y
     * el Motor busca desde los muñones (`eje_comun_munones`) el eje que menos retención deja en todos; las siguientes se
     * arman con ése, y las paredes quedan paralelas. */
    const [pilaresTele, setPilaresTele] = useState<{ fdi: number; malla: string; margen: number[][]; eje: number[] }[]>([]);
    const [ejeComunTele, setEjeComunTele] = useState<{ eje: number[]; detalle: string } | null>(null);
    const [usarEjeComun, setUsarEjeComun] = useState(true);
    const [errorTele, setErrorTele] = useState<string | null>(null);
    const [armandoTele, setArmandoTele] = useState(false);
    const [verTele, setVerTele] = useState<'primaria' | 'secundaria'>('primaria');
    const talladaRef = useRef<Tallada | null>(null);
    // la incrustación y el onlay siguen el camino de la corona (pieza de biblioteca, oclusión) y cambian la cáscara
    const cavidad = tipo === 'incrustacion' || tipo === 'onlay';
    const comoCorona = tipo !== 'carilla' && tipo !== 'perno' && tipo !== 'telescopica';
    // la pieza de la carilla: el Pre-Op (o el encerado) registrado contra la arcada tallada por lo no tallado
    const [preop, setPreop] = useState<PreopRegistrado | null>(null);
    const [preopRuta, setPreopRuta] = useState('');
    const [registrandoPreop, setRegistrandoPreop] = useState(false);
    const [errorPreop, setErrorPreop] = useState<string | null>(null);
    /** La cáscara viva en WebAssembly: las herramientas (suavizar, emergencia, espesor) trabajan sobre ella. */
    const cascara = useRef<Solido | null>(null);
    // La vista del lienzo (derecha y arriba de la pantalla) para inclinar el eje de la carilla «como se ve».
    const vistaLienzo = useRef<(() => { derecha: [number, number, number]; arriba: [number, number, number]; hacia: [number, number, number] }) | null>(null);
    // El eje de inserción de la carilla que eligió el profesional; null = el que propone la cáscara.
    const [ejeInsercion, setEjeInsercion] = useState<number[] | null>(null);
    const [emergencia, setEmergencia] = useState({ um: 0, fuente: '' });
    // CORONA SOBRE IMPLANTE: el canal del tornillo va con la cáscara que lo tiene (y las que salen de ella)
    const [canal, setCanal] = useState({ diametro: '', fuente: '' });
    // el anclaje extracoronal de bola: forma genérica con las medidas del sistema que use el técnico, y su fuente
    /** El punto del anclaje marcado con un clic sobre la corona (en lugar de mesial/distal a una altura). */
    const [anclajePunto, setAnclajePunto] = useState<number[] | null>(null);
    const [anclajeCfg, setAnclajeCfg] = useState({ lado: 'distal' as 'mesial' | 'distal' | 'punto', alto: '', bola: '', cuello: '', largo: '', separacion: '', fuente: '' });
    const [anclaje, setAnclaje] = useState<AnclajeDisenado | null>(null);
    const [errorAnclaje, setErrorAnclaje] = useState<string | null>(null);
    const canalDe = useRef(new WeakMap<Solido, { origen: number[]; eje: number[]; diametro_mm: number; fuente: string }>());
    // EL ESCULPIDO (fase 4): el pincel y el morph de Apex sobre una copia de la cáscara, dibujada en vivo.
    const esculpidor = useRef<Esculpidor | null>(null);
    const [modoEsculpir, setModoEsculpir] = useState<0 | 1 | 2 | 3 | 4 | 5 | 6 | 'morph' | 'mover' | 'zonas' | 'tirar' | 'disco' | null>(null);
    /** PINTAR Y TIRAR: qué hace el gesto (pintar lo que se mueve, lo quieto, borrar, o tirar) y el ancho de la banda elástica. */
    const [subTirar, setSubTirar] = useState<'movil' | 'elastico' | 'quieto' | 'borrar' | 'tirar'>('movil');
    const [banda, setBanda] = useState(1.5);
    const [pintados, setPintados] = useState(0);
    /** Abrasión de las puntas de las cúspides (mm), absoluta desde que se empezó; «Zonas» y ella se fijan mutuamente. */
    const [abrasionMm, setAbrasionMm] = useState(0);
    const [puntasAbrasion, setPuntasAbrasion] = useState<number | null>(null);
    /** DISCO DE CORTE: colocado con un clic; profundidad, inclinación (dos ejes) y radio, absolutos desde que se colocó. */
    const DISCO0 = { profundidad: 0, a: 0, b: 0, radio: 2.5 };
    const [disco, setDisco] = useState<typeof DISCO0 & { colocado: boolean; cortados?: number; frenados?: number }>({ ...DISCO0, colocado: false });
    /** Lo que queda fijo al esculpir (puntas de las cúspides, ecuador) y cuántos puntos de cada cosa marcó el núcleo. */
    const [fijar, setFijar] = useState({ cuspides: false, ecuador: false });
    const [fijados, setFijados] = useState<number | null>(null);
    const [rehechos, setRehechos] = useState(0);
    const TRANSF0 = { tx: 0, ty: 0, tz: 0, rz: 0, ancho: 1, alto: 1 };
    const [transf, setTransf] = useState(TRANSF0);
    // el modelado por zonas de Apex (cúspides, fosa, ecuador): valores absolutos desde que se empezó
    const ZONAS0 = { cuspides: 0, fosa: 0, ecuador: 0 };
    const [zonas, setZonas] = useState(ZONAS0);
    const [pincel, setPincel] = useState({ radio: 1.5, fuerza: 0.03 });
    const [vivo, setVivo] = useState<{ posiciones: Float32Array; indices: Uint32Array; version: number; colores?: Float32Array | null } | null>(null);
    // INSPECCIÓN (fase 7, #13): un mapa pintado sobre la cáscara. Para VER dónde; lo que aprueba lo mide el Motor
    // «Medir»: dos puntos dan la distancia; tres, también el ángulo en el del medio. El cuarto clic empieza de nuevo
    const [midiendo, setMidiendo] = useState(false);
    const [cortando, setCortando] = useState(false);
    const [medida, setMedida] = useState<number[][]>([]);
    const [inspeccion, setInspeccion] = useState<'espesor' | 'socavado' | 'munon' | 'antagonista' | 'movimientos' | null>(null);
    // EL ARTICULADOR: el resultado vale para la cáscara con la que se simuló; la pose es la que se dibuja del antagonista
    const [articulador, setArticulador] = useState<{ r: Articulador; de: Solido } | null>(null);
    const [poseAntagonista, setPoseAntagonista] = useState<number[] | null>(null);
    const [resumenMapa, setResumenMapa] = useState<string | null>(null);
    const antagonistaStl = useRef<{ ruta: string; bytes: Uint8Array } | null>(null);
    /** Lo que se recortó contra los vecinos y el antagonista (para decirlo), y si el esculpidor ya tiene cargado su entorno. */
    const [recorte, setRecorte] = useState<string | null>(null);
    const entornoCargado = useRef<unknown>(null);
    const [trazos, setTrazos] = useState(0);
    const tomado = useRef<[number, number, number] | null>(null);
    const cuadroPendiente = useRef(false);
    const [armando, setArmando] = useState(false);
    const [errorSolido, setErrorSolido] = useState<string | null>(null);
    const [avisoEje, setAvisoEje] = useState<string | null>(null);
    // EL PUENTE: cada pilar se diseña como una corona (margen, corona, oclusión) y se guarda; con dos, `armarPuente`
    // (la misma cadena que `?pantalla=prueba-puente`). El margen del Motor es uno por malla y los archivos de la corona se
    // pisan con el pilar siguiente: por eso se guarda un controlador propio y los bytes de la corona en oclusión.
    const pilaresPuente = useRef<(PilarPuente & { stl: string })[]>([]);
    const [pilaresFdi, setPilaresFdi] = useState<number[]>([]);
    const [planPuente, setPlanPuente] = useState<PlanUnidades | null>(null);
    const [conectorPuente, setConectorPuente] = useState({ area_mm2: 0, fuente: '' });
    const [notaFabricante, setNotaFabricante] = useState<string | null>(null);
    const [enciaPuente, setEnciaPuente] = useState({ usar: false, separacion_mm: 0, fuente: '' });
    // la encía rosa del puente (`encia_puente`): las cotas las pone quien diseña, con su fuente; sin valores por defecto
    const [enciaRosa, setEnciaRosa] = useState({ cubre_mm: '', separacion_mm: '', papila_mm: '', fuente: '', convexa: false });
    const [enciaRosaHecha, setEnciaRosaHecha] = useState<EnciaPuente | null>(null);
    const [errorEnciaRosa, setErrorEnciaRosa] = useState<string | null>(null);
    const [armandoEnciaRosa, setArmandoEnciaRosa] = useState(false);
    const [verEnciaRosa, setVerEnciaRosa] = useState(false);
    const [pasosPuente, setPasosPuente] = useState<PasoPuente[]>([]);
    const [armandoPuente, setArmandoPuente] = useState(false);
    const [errorPuente, setErrorPuente] = useState<string | null>(null);
    const puenteArmado = useRef<PuenteArmado | null>(null);
    // EL MODELO: la arcada cerrada contra una base plana (`modelo`), con las medidas de la base declaradas
    const [baseModelo, setBaseModelo] = useState<BaseModelo>(BASE_VACIA);
    const [modelo, setModelo] = useState<ModeloImprimible | null>(null);
    const [armandoModelo, setArmandoModelo] = useState(false);
    const [errorModelo, setErrorModelo] = useState<string | null>(null);
    const [puenteMedido, setPuenteMedido] = useState<PuenteMedido | null>(null);
    // EL TROQUEL: el contorno lo marca el técnico con clics sobre el modelo (no se deduce, como el margen)
    const [contornoTroquel, setContornoTroquel] = useState<number[][]>([]);
    // varios troqueles (los pilares de un puente): los ya marcados, cada uno con la pieza que dice el técnico
    const [troquelesHechos, setTroquelesHechos] = useState<{ contorno: number[][]; fdi: number }[]>([]);
    const [fdiTroquel, setFdiTroquel] = useState<number>(0);
    const [marcandoTroquel, setMarcandoTroquel] = useState(false);
    // el panel flotante de cotas tapa media vista (marcar el contorno del troquel alrededor de un molar): se pliega
    const [panelPlegado, setPanelPlegado] = useState(false);
    const [cotasTroquel, setCotasTroquel] = useState<CotasTroquel>(TROQUEL_VACIO);
    const [troquel, setTroquel] = useState<TroquelCortado | null>(null);
    // Sólo la vista: el troquel levantado por el «arriba» del modelo, para ver sus paredes y los pines sin cortar.
    const [separarTroquel, setSepararTroquel] = useState(false);
    const [cortandoTroquel, setCortandoTroquel] = useState(false);
    // ENVIAR: el Motor arma la carpeta con lo que midió y aprobó en «Sólido»; acá sólo se elige qué dice el pedido
    const [pedidoLab, setPedidoLab] = useState<PedidoLab>({ material: '', color: '', detalle_material: '' });
    const [envio, setEnvio] = useState<CasoEnviado | null>(null);
    const [enviando, setEnviando] = useState(false);
    const [errorEnvio, setErrorEnvio] = useState<string | null>(null);

    useEffect(() => {
        // El manifiesto de la biblioteca sale del MISMO archivo que lee el Motor, así que la
        // lista de piezas no puede divergir de lo que `colocar` acepta.
        // los instaladores traen la libre (`Frontend/biblioteca-libre`); desde el código hay que copiarla: sin ella, lista
        // vacía y se dice abajo
        fetch('/coronas/coronas.json').then((r) => (r.ok ? r.json() : Promise.reject()))
            .then(setBiblioteca, () => setBiblioteca({ origen: '', convencion: '', coronas: [] }));
        pedir<Capacidades>('capacidades').then((r) => {
            if (r.ok) setCapacidades(r.resultado);
            else setMotorCaido(r.error);
        });
    }, []);

    const catalogar = async (dir: string = carpeta) => {
        setLeyendo(true);
        setErrorCaso(null);
        const r = await pedir<Catalogo>('catalogar', { carpeta: dir });
        setLeyendo(false);
        if (r.ok) {
            setCatalogo(r.resultado);
            if (dir === carpeta) localStorage.setItem('cad.carpeta', carpeta);
        } else {
            setCatalogo(null);
            setErrorCaso(r.error);
        }
    };

    // Los archivos que se arrastraron o eligieron: se copian a una carpeta del caso en el Motor y se catalogan.
    // Una segunda tanda se AGREGA al caso subido (el antagonista que faltaba); «Nuevo caso» empieza otro.
    const [subiendo, setSubiendo] = useState<string | null>(null);
    const casoSubido = useRef<string | null>(null);
    const nuevoCaso = () => {
        casoSubido.current = null;
        setCatalogo(null); setErrorCaso(null); setAbierta(null); setMalla(null);
    };
    const subir = async (archivos: File[]) => {
        setErrorCaso(null);
        const caso = casoSubido.current ?? `caso_${Date.now().toString(36)}`;
        casoSubido.current = caso;
        let dir = '';
        for (const [k, f] of archivos.entries()) {
            setSubiendo(archivos.length > 1 ? `Subiendo ${k + 1} de ${archivos.length}…` : 'Subiendo…');
            const r = await subirAlMotor(caso, f);
            if (!r.ok) { setSubiendo(null); setErrorCaso(`${f.name}: ${r.error}`); return; }
            dir = r.resultado.carpeta;
        }
        setSubiendo(null);
        setAbierta(null); setMalla(null);
        await catalogar(dir);
    };

    // Cambiar de malla (abrir otra o editarla) invalida el margen: la curva es índices de vértice de OTRA
    // superficie, y dibujarla sobre ésta la pondría en cualquier lado.
    const olvidarLoDeLaMalla = () => {
        setClics([]);
        setMargen(null);
        // ...y con él todo lo que se apoyaba en el margen viejo: la corona y los pasos confirmados después del caso.
        setCorona(null);
        setOclusion(null);
        setPreop(null); setErrorPreop(null);
        setModelo(null); setEnvio(null); setTroquel(null); setContornoTroquel([]); setTroquelesHechos([]); setMarcandoTroquel(false);
        setListos((l) => new Set([...l].filter((x) => x === 'caso')));
        // las piezas guardadas eran de la otra malla (el Motor las descarta al abrirla de nuevo)
        fotos.current.clear(); setPiezasArcada(null); setErrorPiezas(null);
    };

    // Rehacer un paso deja sin confirmar ése y los que venían después: lo confirmado era OTRO margen u otra corona.
    const desconfirmarDesde = (id: PasoCadId) => {
        const desde = PASOS.findIndex((p) => p.id === id);
        setListos((l) => new Set([...l].filter((x) => PASOS.findIndex((p) => p.id === x) < desde)));
    };

    const abrir = async (p: PiezaCaso) => {
        setAbierta(p);
        setMalla(null);
        const r = await pedir<MallaAbierta>('abrir_malla', { ruta: p.ruta });
        if (r.ok) setMalla(r.resultado);
        else { setErrorCaso(r.error); setAbierta(null); }
        olvidarLoDeLaMalla();
    };

    // ── EL EDITOR DE MALLAS: seleccionar (polígono o pedazo) y actuar. La selección la hace el Motor sobre la malla de
    //    trabajo (`editar_malla`); acá sólo se dibuja el polígono y se pinta la muestra de lo marcado. ──────────────
    type SeleccionMalla = { poligono: number[][]; matriz: number[] } | { punto: number[] };
    const [editando, setEditando] = useState(false);
    const [modoSeleccion, setModoSeleccion] = useState<'poligono' | 'pedazo' | 'puente'>('poligono');
    // los dos clics del puente, sobre el mismo borde
    const [puentePts, setPuentePts] = useState<number[][]>([]);
    const [soloVisible, setSoloVisible] = useState(true);
    const [seleccion, setSeleccion] = useState<SeleccionMalla | null>(null);
    const [marcadas, setMarcadas] = useState<{ caras: number; puntos: number[][] } | null>(null);
    const [diametroAgujero, setDiametroAgujero] = useState('');
    const [pasadas, setPasadas] = useState('');
    const [maxPedazo, setMaxPedazo] = useState('');
    const [edicion, setEdicion] = useState<{ texto: string; error?: boolean; deshacer: number } | null>(null);
    const [editOcupado, setEditOcupado] = useState(false);
    useEffect(() => { setSeleccion(null); setMarcadas(null); setPuentePts([]); }, [malla?.malla, modoSeleccion, editando]);
    useEffect(() => { if (activo !== 'caso' && activo !== 'margen') setEditando(false); }, [activo]);
    useEffect(() => {
        if (!seleccion || !malla) { setMarcadas(null); return; }
        let vivo = true;
        pedir<{ caras_marcadas: number; puntos: number[][] }>('editar_malla', { malla: malla.malla, accion: 'contar', solo_visible: soloVisible, ...seleccion })
            .then((r) => { if (vivo) setMarcadas(r.ok ? { caras: r.resultado.caras_marcadas, puntos: r.resultado.puntos } : null); });
        return () => { vivo = false; };
    }, [seleccion, soloVisible]); // eslint-disable-line react-hooks/exhaustive-deps
    const editar = async (accion: 'borrar' | 'recortar' | 'separar' | 'cerrar_agujeros' | 'puente' | 'alisar' | 'quitar_pedazos' | 'deshacer') => {
        if (!malla) return;
        const args: Record<string, unknown> = { malla: malla.malla, accion, solo_visible: soloVisible };
        if (accion !== 'deshacer' && accion !== 'quitar_pedazos' && accion !== 'puente' && seleccion) Object.assign(args, seleccion);
        if (accion === 'puente') args.puntos = puentePts;
        if (accion === 'quitar_pedazos') args.max_caras = Number(maxPedazo);
        if (accion === 'alisar') args.iteraciones = Number(pasadas);
        if (accion === 'cerrar_agujeros' && !seleccion) args.max_diametro_mm = Number(diametroAgujero.replace(',', '.'));
        setEditOcupado(true);
        const r = await pedir<MallaAbierta & { aprueba: boolean; avisos: string[]; deshacer: number; caras_antes: number;
            editado?: { agujeros?: { cerrados: unknown[]; no_cerrados: { motivo: string }[] }; parte?: MallaAbierta;
                alisado?: { vertices_movidos: number; movimiento_max_mm: number; movimiento_medio_mm: number };
                puente?: { area_parche_mm2: number; cuerda_mm: number } } }>('editar_malla', args);
        setEditOcupado(false);
        if (!r.ok) { setEdicion({ texto: r.error, error: true, deshacer: edicion?.deshacer ?? 0 }); return; }
        const g = r.resultado;
        if (!g.aprueba) { setEdicion({ texto: g.avisos.join(' '), error: true, deshacer: edicion?.deshacer ?? 0 }); return; }
        const que = accion === 'deshacer' ? 'Deshecho'
            : accion === 'cerrar_agujeros' ? `${g.editado?.agujeros?.cerrados.length ?? 0} agujero(s) cerrado(s)`
            : accion === 'separar' ? `Separado a «${g.editado?.parte?.malla}»` : accion === 'recortar' ? 'Recortado'
            : accion === 'quitar_pedazos' ? 'Sueltos quitados' : accion === 'alisar' ? 'Alisado'
            : accion === 'puente' ? `Puente de ${g.editado?.puente?.cuerda_mm.toFixed(2).replace('.', ',')} mm, `
              + `${g.editado?.puente?.area_parche_mm2.toFixed(2).replace('.', ',')} mm² rellenados` : 'Borrado';
        const al = g.editado?.alisado;
        setEdicion({ texto: al
            ? `${que}: ${al.vertices_movidos.toLocaleString('es-AR')} vértices, se movieron hasta ${al.movimiento_max_mm.toFixed(3).replace('.', ',')} mm `
              + `(en promedio ${al.movimiento_medio_mm.toFixed(3).replace('.', ',')}). El margen se vuelve a trazar.`
            : `${que}: ${g.caras_antes.toLocaleString('es-AR')} → ${g.triangulos.toLocaleString('es-AR')} triángulos, `
              + `${g.pedazos} pedazo(s). El margen se vuelve a trazar.`, deshacer: g.deshacer });
        setMalla((m) => (m ? { ...m, ...g } : m));
        olvidarLoDeLaMalla();
        setSeleccion(null); setPuentePts([]);
    };

    // ── EL CONTROLADOR DE APEX ────────────────────────────────────────────────────────────
    //
    // La malla de TRABAJO entera (no la vista Draco) que dejó `abrir_malla`, leída por el código de Apex en WebAssembly.
    // Mismas coordenadas que la del Motor: la curva que sale de acá es la que `fijar_margen` valida.
    useEffect(() => {
        if (!malla?.stl) return;
        let vivo = true;
        setControladorListo(null);
        void (async () => {
            const [rs, bytes] = await Promise.all([geometria(), fetch(archivoDelMotor(malla.stl!)).then((r) => r.arrayBuffer())]);
            if (!vivo) return;
            controlador.current?.c.free();
            controlador.current = { malla: malla.malla, c: new rs.ControladorMargen(new Uint8Array(bytes)) };
            setControladorListo(malla.malla);
        })().catch((e) => { if (vivo) setErrorMargen(`No se pudo preparar el margen de Apex: ${(e as Error).message}`); });
        return () => { vivo = false; };
    }, [malla]);

    // ── EL MARGEN ─────────────────────────────────────────────────────────────────────────
    //
    // Se recalcula ENTERO en cada anclaje. Suena caro y no lo es: medido sobre una arcada de
    // 210.504 caras, la geodésica de ocho tramos tarda 0,25 s. Recalcular entero evita el
    // error de arrastrar tramos viejos cuando alguien mueve un anclaje del medio.
    useEffect(() => {
        // los anclajes de una pieza guardada que se vuelve a abrir: su margen ya está en el Motor y confirmado; trazarlo
        // de nuevo lo desconfirmaría y volvería a colocar la corona encima de la que se guardó
        if (clicsRestaurados.current !== null && clicsRestaurados.current === clics) { clicsRestaurados.current = null; return; }
        desconfirmarDesde('margen');
        const delProyecto = !!malla && clics.length < 3 && !!margenProyecto && abierta?.archivo === margenProyecto.archivo;
        if (!malla || (clics.length < 3 && !delProyecto)) { setMargen(null); return; }
        let vivo = true;
        let pedido: Promise<import('../../motor').Respuesta<Margen>>;
        if (delProyecto) {
            pedido = pedir<Margen>('fijar_margen', { malla: malla.malla, puntos: margenProyecto!.puntos, anclajes: [], origen: 'proyecto' });
        } else if (metodo === 'apex') {
            // La curva la traza Apex acá; el Motor la valida (se despega, quiebre) y recién ahí la guarda para la corona.
            const ctl = controlador.current;
            if (!ctl || ctl.malla !== malla.malla || controladorListo !== malla.malla) return;
            ctl.c.limpiar();
            for (const [x, y, z] of clics) ctl.c.agregar(x, y, z, true, false);
            const ternas = (a: Float32Array) => Array.from({ length: a.length / 3 }, (_, i) => [a[3 * i], a[3 * i + 1], a[3 * i + 2]]);
            pedido = pedir<Margen>('fijar_margen', { malla: malla.malla, puntos: ternas(ctl.c.curva()), anclajes: ternas(ctl.c.nodos()) });
        } else {
            pedido = pedir<Margen>('margen', { malla: malla.malla, clics });
        }
        setTrazando(true);
        pedido.then((r) => {
            if (!vivo) return;
            setTrazando(false);
            if (r.ok) setMargen(r.resultado);
            else {
                // La negativa del Motor ocupa el lugar del resultado; no se guarda una curva
                // vieja al lado de un error, porque se leería la curva.
                setMargen(null);
                setErrorMargen(r.error);
            }
        });
        return () => { vivo = false; };
    }, [malla, clics, metodo, controladorListo, margenProyecto, abierta]);

    // EL ANTAGONISTA ES LA ARCADA DE ENFRENTE, y sale del catálogo: es el único dato que
    // resuelve hacia dónde es oclusal. Se elige solo porque ya está identificado, pero se
    // dice cuál se usó — elegir la arcada equivocada pone la corona al revés.
    const antagonista = useMemo(() => {
        if (!catalogo || !abierta?.arcada) return null;
        const otra = abierta.arcada === 'superior' ? 'inferior' : 'superior';
        return catalogo.identificadas.find((p) => p.rol === 'arcada' && p.arcada === otra)
            ?? null;
    }, [catalogo, abierta]);

    useEffect(() => {
        if (activo !== 'corona' || !malla || !margen?.aprueba || !antagonista) return;
        let vivo = true;
        // El deslizador de giro dispara esto en cada tick: se espera a que se quede quieto un momento (cada pedido
        // cuesta segundos y el Motor atiende de a uno).
        const t = setTimeout(async () => {
            if (!vivo) return;
            setColocando(true);
            // El antagonista tiene que estar EN EL MOTOR, no en la pantalla: se carga sin mostrarlo, UNA vez (abrirlo
            // de nuevo en cada giro costaba ~2 s por tick).
            if (!antagonistaCargado.current.has(antagonista.ruta)) {
                const ra = await pedir<MallaAbierta>('abrir_malla', { ruta: antagonista.ruta });
                antagonistaCargado.current.add(antagonista.ruta);
                if (ra.ok) setAntagonistaVista((v) => ({ ...v, [antagonista.ruta]: archivoDelMotor(ra.resultado.archivo) }));
            }
            const nombre = antagonista.archivo.replace(/\.[^.]+$/, '');
            const r = await pedir<Corona>('corona', {
                malla: malla.malla, antagonista: nombre, fdi,
                ...(forma ? { forma } : {}),
                // con el margen de Apex la franja cervical la rehace la cáscara: el Motor coloca sin adaptar
                ...(metodo === 'apex' ? { cascara: 'apex' } : {}),
                ...(giro === null ? {} : { giro_grados: giro }),
                ...(cuspides !== 1 && fdi % 10 >= 4 ? { cuspides } : {}),
                ...(contactosMano.mesial ? { contacto_mesial: contactosMano.mesial } : {}),
                ...(contactosMano.distal ? { contacto_distal: contactosMano.distal } : {}),
                // el proyecto trae un implante en esta pieza: el margen es el del ti-base y el ancho no sale de ahí
                ...(catalogo?.proyecto?.implantes.some((i) => i.fdi === fdi) ? { sobre_implante: true } : {}),
            });
            if (!vivo) return;
            setColocando(false);
            setCorona(r.ok ? r.resultado : { aprueba: false, avisos: [r.error] });
            desconfirmarDesde('corona');
            // la oclusión y el sólido se apoyaban en la corona vieja
            setOclusion(null); setErrorOclusion(null);
            setSolido(null); cascara.current?.free(); cascara.current = null;
        }, 350);
        return () => { vivo = false; clearTimeout(t); };
    }, [activo, malla, margen, antagonista, fdi, forma, giro, cuspides, metodo, contactosMano, catalogo]);

    /** Los valores del articulador que se cargaron en su panel (se guardan en este navegador): el Motor se niega si falta
     *  alguno o su fuente, y lo dice. La corona va en el maxilar si su pieza es del 1 o el 2. */
    const dinamicoDelArticulador = () => {
        let v: Record<string, string> = {};
        try { v = JSON.parse(localStorage.getItem('cad.articulador') ?? '{}'); } catch { /* sin almacenamiento */ }
        const n = (x?: string) => Number((x ?? '').replace(',', '.'));
        const lado = (g?: string, b?: string, i?: string) => ({ guia_grados: n(g), bennett_grados: n(b), desplazamiento_inmediato_mm: n(i || '0') });
        return {
            en: [1, 2, 5, 6].includes(Math.floor(fdi / 10)) ? 'maxilar' : 'mandibula',
            ...montajeYRecorridos(v),
            condilos: { izquierdo: lado(v.guiaI, v.bennettI, v.issI), derecho: lado(v.guiaD, v.bennettD, v.issD), fuente: v.fuenteCondilos ?? '' },
            paso_mm: 1.0,
        };
    };
    const ajustarOclusion = async () => {
        setErrorOclusion(null); setOclusion(null); setSolido(null); cascara.current?.free(); cascara.current = null;
        if (!malla || !corona?.stl) { setErrorOclusion('Falta la corona.'); return; }
        setAjustando(true);
        const r = await pedir<Oclusion>('oclusion', {
            malla: malla.malla, antagonista_mm: distancias.antagonista_um / 1000, vecino_mm: distancias.vecino_um / 1000,
            entrada_vecino_mm: distancias.entrada_um / 1000, fuente: distancias.fuente,
            ...(conMovimientos ? { dinamico: registro
                ? { en: [1, 2, 5, 6].includes(Math.floor(fdi / 10)) ? 'maxilar' : 'mandibula',
                    registro: { texto: registro.texto, formato: registro.nombre.toLowerCase().endsWith('.json') ? 'json' : 'csv', paso_mm: 0.5 } }
                : dinamicoDelArticulador() } : {}),
            enfrentadas_modo: modoEnfrentadas,
            ...(sinVecino ? { sin_vecino: [sinVecino] } : {}),
        });
        setAjustando(false);
        if (r.ok) setOclusion(r.resultado); else setErrorOclusion(r.error);
    };

    // la pieza que se mira en este paso: la ajustada si ya hay oclusión, si no la colocada (como el lienzo)
    const piezaDelMapa = activo === 'oclusion' && oclusion?.archivo ? 'oclusion'
        : (activo === 'corona' || activo === 'oclusion') && corona?.archivo ? 'corona' : null;
    useEffect(() => {
        setErrorMapa(null);
        if (!verMapa || !malla || !piezaDelMapa || colocando || ajustando) { setMapa(null); return; }
        let sigue = true;
        setMidiendoMapa(true);
        void pedir<MapaDistancias>('mapa_distancias', { malla: malla.malla, pieza: piezaDelMapa }).then((r) => {
            if (!sigue) return;
            setMidiendoMapa(false);
            const m = r.ok ? r.resultado : null;
            if (!m?.posiciones || !m.indices) { setErrorMapa(r.ok ? r.resultado.avisos.join(' ') : r.error); setMapa(null); return; }
            const n = m.posiciones.length / 3, col = new Float32Array(3 * n);
            const dudoso = new Set(m.dudoso ?? []);
            for (let i = 0; i < n; i++) {
                const a = m.antagonista_mm?.[i], v = m.vecino_mm?.[i];
                const d = Math.min(a ?? Infinity, v ?? Infinity);
                col.set(dudoso.has(i) ? [0.55, 0.55, 0.55] : colorDistancia(d), 3 * i);
            }
            setMapa({ r: m, vivo: { posiciones: new Float32Array(m.posiciones), indices: new Uint32Array(m.indices), version: Date.now(), colores: col } });
        });
        return () => { sigue = false; setMidiendoMapa(false); };
    }, [verMapa, malla, piezaDelMapa, corona, oclusion, colocando, ajustando]); // eslint-disable-line react-hooks/exhaustive-deps

    /** Lleva la cáscara al Motor para medirla (cemento real, espesor, antagonista, estanca) y la deja como la actual. */
    const medirCascara = async (s: Solido) => {
        if (!malla || (comoCorona && !corona?.oclusal)) return;
        if (cascara.current && cascara.current !== s) cascara.current.free();
        cascara.current = s;
        if (esculpidor.current) { esculpidor.current.free(); esculpidor.current = null; setModoEsculpir(null); setVivo(null); }
        // la vista del puente armado no puede quedar tapando la cáscara nueva
        if (puenteArmado.current) { soltarPuente(); setVivo(null); setPasosPuente([]); }
        const r = await pedir<SolidoMedido>('medir_solido', {
            malla: malla.malla, posiciones: Array.from(s.posiciones), indices: Array.from(s.indices),
            // la carilla se mide por SU eje de inserción (vestibular), el que propuso la cáscara
            oclusal: tipo === 'carilla' ? Array.from(s.eje) : corona!.oclusal, tipo,
            eje_insercion: Array.from(s.eje),
            espaciador_mm: material.espaciador_um / 1000, rampa_mm: material.rampa_mm, fuente: fuenteDelMaterial(material),
            externos: Array.from(s.externos), espesor_minimo_mm: material.espesor_mm,
            // la carilla también por zona: el Motor corta el tercio incisal por el eje largo (el oclusal de la arcada)
            espesor_incremento_oclusal_mm: material.incremento_oclusal_mm,
            ...(material.franja_min_mm && material.franja_transicion_mm && material.fuente_franja?.trim()
                ? { franja_margen: { minimo_mm: material.franja_min_mm, transicion_mm: material.franja_transicion_mm, fuente: material.fuente_franja } } : {}),
            auditoria: { valida_para_produccion: s.valida, aviso: s.aviso, eje_corregido: s.eje_corregido, puntos_munon_expuestos: s.expuestos },
            ...(canalDe.current.has(s) ? { canal: canalDe.current.get(s) } : {}),
            // el provisorio cáscara: el cemento y el muñón se miden contra el diente tallado en la computadora
            ...(talladaRef.current ? { munon_de: talladaRef.current.malla, margen: talladaRef.current.margen } : {}),
            ...(tipo === 'corona' && estructura !== 'anatomica' ? {
                estructura,
                ...(reduccion.capa_max_mm > 0 && reduccion.fuente_capa.trim() ? { capa_maxima: { mm: reduccion.capa_max_mm, fuente: reduccion.fuente_capa } } : {}),
            } : {}),
        });
        if (r.ok) setSolido(r.resultado); else setErrorSolido(r.error);
    };

    // el Pre-Op se registró excluyendo la zona que encierra ESTE margen: si el margen cambia, el registro no vale
    useEffect(() => { setPreop(null); setErrorPreop(null); setEjeInsercion(null); }, [margen]);

    const registrarPreop = async () => {
        setErrorPreop(null); setPreop(null); setSolido(null);
        if (!malla || !preopRuta) return;
        setRegistrandoPreop(true);
        const r = await pedir<PreopRegistrado>('registrar_preop', { malla: malla.malla, ruta: preopRuta });
        setRegistrandoPreop(false);
        if (r.ok) setPreop(r.resultado); else setErrorPreop(r.error);
    };

    /** Inclina el eje de la carilla PASO_EJE grados hacia donde se ve en pantalla y vuelve a armar. Gira alrededor del
     *  arriba de la vista (izquierda/derecha) o de la derecha (arriba/abajo): con +θ alrededor del arriba, lo que mira
     *  al observador se corre a la derecha; alrededor de la derecha, se corre hacia abajo. */
    /** El eje propuesto: el de la carilla lo da su cáscara; el de la corona, la dirección oclusal de «Corona». */
    const ejePropuesto = (s: Solido): number[] => (tipo === 'carilla' ? Array.from(s.eje_propuesto) : corona?.oclusal ?? []);
    const inclinarEje = (hacia: 'izq' | 'der' | 'arriba' | 'abajo' | 'vista' | null) => {
        const s0 = cascara.current;
        if (!s0 || armando) return;
        if (hacia === null) { setEjeInsercion(null); setAvisoEje(null); void generarSolido(null); return; }
        const v = vistaLienzo.current?.();
        if (!v) return;
        if (hacia === 'vista') {
            // «Desde la vista», la forma habitual en los CAD de laboratorio: se mira la preparación desde donde va a
            // entrar la carilla y esa dirección (de la pieza hacia el observador) pasa a ser el eje. Mirada desde atrás
            // (contra el propuesto) se niega en vez de darla vuelta callada: Apex la invertiría sin decir nada.
            const p = ejePropuesto(s0);
            if (v.hacia[0] * p[0] + v.hacia[1] * p[1] + v.hacia[2] * p[2] <= 0) {
                setAvisoEje(tipo === 'carilla' ? 'La vista mira la preparación desde atrás: girala hasta ver la cara tallada de frente, desde donde entra la carilla.'
                    : 'La vista mira el muñón desde abajo: girala hasta verlo desde oclusal, desde donde entra la corona.');
                return;
            }
            void probarEje([...v.hacia]);
            return;
        }
        const [eje, ang] = hacia === 'izq' || hacia === 'der'
            ? [v.arriba, hacia === 'der' ? PASO_EJE : -PASO_EJE] : [v.derecha, hacia === 'abajo' ? PASO_EJE : -PASO_EJE];
        const n = new THREE.Vector3(...Array.from(s0.eje) as [number, number, number])
            .applyAxisAngle(new THREE.Vector3(...eje), THREE.MathUtils.degToRad(ang)).normalize();
        void probarEje([n.x, n.y, n.z]);
    };

    /** Arma la carilla con el eje nuevo; si la cáscara se niega (p. ej. socavado contra ese eje), vuelve a armarla con el
     *  anterior y deja dicho por qué: si no, el bloque del eje desaparecía y «Generar sólido» reintentaba el eje malo. */
    const probarEje = async (eje: number[]) => {
        const previo = ejeInsercion;
        const err = await generarSolido(eje);
        if (!err) { setEjeInsercion(eje); setAvisoEje(null); return; }
        await generarSolido(previo);
        setAvisoEje(`Con ese eje la carilla no se arma: ${err} Quedó el eje anterior.`);
    };

    const generarSolido = async (eje: number[] | null = ejeInsercion): Promise<string | null> => {
        setErrorSolido(null); setSolido(null);
        const ctl = controlador.current;
        if (metodo !== 'apex') { setErrorSolido('El sólido usa el margen de Apex: volvé a «Margen» y elegí «Apex».'); return 'El sólido usa el margen de Apex: volvé a «Margen» y elegí «Apex».'; }
        if (!malla || !ctl || ctl.malla !== malla.malla) { setErrorSolido('Falta el margen.'); return 'Falta el margen.'; }
        // La carilla copia el Pre-Op registrado; la corona de biblioteca no sirve de pieza (deuda, 06/12).
        if (tipo === 'carilla' && !preop?.stl) { setErrorSolido('La carilla sale del Pre-Op: registralo arriba primero.'); return 'La carilla sale del Pre-Op: registralo arriba primero.'; }
        if (comoCorona && (!corona?.stl || !corona.oclusal)) { setErrorSolido('Falta la pieza de biblioteca (paso «Corona»).'); return 'Falta la pieza de biblioteca (paso «Corona»).'; }
        // La cáscara se arma sobre la corona AJUSTADA: la de «Corona» todavía penetra al antagonista.
        if (comoCorona && !oclusion?.stl) { setErrorSolido('Falta ajustar la oclusión: el sólido se arma sobre la corona ya en contacto.'); return 'Falta ajustar la oclusión: el sólido se arma sobre la corona ya en contacto.'; }
        setArmando(true);
        try {
            let pieza = tipo === 'carilla' ? preop!.stl! : oclusion!.stl!;
            setErrorEstructura(null);
            if (tipo === 'corona' && estructura !== 'anatomica') {
                const re = await pedir<EstructuraReducida>('reducir_corona', {
                    malla: malla.malla, oclusal: corona!.oclusal,
                    espaciador_mm: material.espaciador_um / 1000, espesor_minimo_mm: material.espesor_mm,
                    ...(estructura === 'cofia' ? { cofia: true } : { reduccion_mm: reduccion.mm, fuente: reduccion.fuente }) });
                if (!re.ok) { setErrorEstructura(re.error); return re.error; }
                pieza = re.resultado.stl;
            }
            const rs = await geometria();
            // provisorio cáscara: la cáscara se arma sobre el diente tallado en la computadora, con el margen de ese muñón
            let ctlGen = ctl.c;
            talladaRef.current = null; setTallada(null);
            if (tipo === 'corona' && estructura === 'anatomica' && provisorio.activo) {
                const rt = await pedir<Tallada>('tallado_virtual', {
                    malla: malla.malla, fdi, oclusal: corona!.oclusal, reduccion_axial_mm: provisorio.axial,
                    reduccion_oclusal_mm: provisorio.oclusal, convergencia_grados: provisorio.conv, fuente: provisorio.fuente });
                if (!rt.ok) { setErrorEstructura(rt.error); return rt.error; }
                if (!rt.resultado.malla) { const m = rt.resultado.avisos.join(' '); setErrorEstructura(m); return m; }
                const arc = await (await fetch(archivoDelMotor(rt.resultado.stl))).arrayBuffer();
                ctlGen = new rs.ControladorMargen(new Uint8Array(arc));
                for (const [x, y, z] of rt.resultado.margen) ctlGen.agregar(x, y, z, true, false);
                talladaRef.current = rt.resultado; setTallada(rt.resultado);
                // por afuera, la copia del diente sano (lo que el provisorio reemplaza) en vez de la corona diseñada
                if (provisorio.copiar) pieza = rt.resultado.diente_stl;
            }
            const buf: ArrayBuffer = await (await fetch(archivoDelMotor(pieza))).arrayBuffer();
            const s = tipo === 'carilla'
                ? rs.generar_carilla(ctl.c, new Uint8Array(buf), material.espaciador_um / 1000, material.margen_um / 1000,
                    material.rampa_mm, material.espesor_mm, fuenteDelMaterial(material), new Float32Array(eje ?? []))
                : cavidad
                ? rs.generar_incrustacion(ctl.c, new Uint8Array(buf), new Float32Array(eje ?? corona!.oclusal!), material.espaciador_um / 1000,
                    material.margen_um / 1000, material.rampa_mm, material.espesor_mm, material.fresa_mm, tipo === 'onlay', fuenteDelMaterial(material))
                : rs.generar_solido(ctlGen, new Uint8Array(buf), new Float32Array(eje ?? corona!.oclusal!), material.espaciador_um / 1000,
                    material.margen_um / 1000, material.rampa_mm, material.espesor_mm, material.fresa_mm, false, fuenteDelMaterial(material));
            if (ctlGen !== ctl.c) ctlGen.free();
            await medirCascara(s);
            return null;
        } catch (e) {
            // Las negativas de la cáscara (sin fuente, fuera de rango, el muñón no se cubre) llegan acá, en castellano.
            const msg = e instanceof Error ? e.message : String(e);
            setErrorSolido(msg);
            return msg;
        } finally {
            setArmando(false);
        }
    };

    const armarPerno = async () => {
        setErrorPerno(null); setPerno(null);
        if (!malla || !margen?.aprueba) { setErrorPerno('Falta el margen: el perno muñón se arma adentro de la línea de terminación.'); return; }
        setArmandoPerno(true);
        const c = pernoCfg;
        const r = await pedir<PernoMunon>('perno_munon', {
            malla: malla.malla, perno: { cemento_mm: c.cemento, fuente: c.fuenteCem },
            munon: { alto_mm: c.alto, convergencia_grados: c.conv, retiro_mm: c.retiro, fuente: c.fuenteMun },
            criterios: { ferula_min_mm: c.ferula, sellado_apical_min_mm: c.sellado, fuente: c.fuenteCrit },
            raiz_mm: c.raiz.trim() ? Number(c.raiz) : null, ...(corona?.oclusal ? { eje: corona.oclusal } : {}) });
        setArmandoPerno(false);
        if (!r.ok) { setErrorPerno(r.error); return; }
        if (!r.resultado.stl) { setErrorPerno(r.resultado.avisos.join(' ')); return; }
        setPerno(r.resultado);
    };

    const armarTele = async () => {
        setErrorTele(null); setTele(null);
        if (!malla || !margen?.aprueba) { setErrorTele('Falta el margen: la primaria arranca en la línea de terminación.'); return; }
        setArmandoTele(true);
        const c = teleCfg;
        const r = await pedir<Telescopica>('telescopica', {
            malla: malla.malla,
            primaria: { cemento_mm: c.cemento, alto_mm: c.alto, conicidad_grados: c.conic, collar_mm: c.collar, hombro_mm: c.hombro, fuente: c.fuentePri },
            secundaria: { espacio_radial_mm: c.radial, espacio_oclusal_mm: c.oclusal, espesor_mm: c.espesor, fuente: c.fuenteSec },
            criterios: { espesor_primaria_min_mm: c.espMin, alto_retentivo_min_mm: c.altoMin, conicidad_min_grados: c.conicMin,
                conicidad_max_grados: c.conicMax, fuente: c.fuenteCrit },
            ...(ejeComunTele && usarEjeComun ? { eje: ejeComunTele.eje } : corona?.oclusal ? { eje: corona.oclusal } : {}) });
        setArmandoTele(false);
        if (!r.ok) { setErrorTele(r.error); return; }
        if (!r.resultado.primaria) { setErrorTele(r.resultado.avisos.join(' ')); return; }
        setVerTele('primaria');
        setTele(r.resultado);
    };

    const anotarPilarTele = () => {
        if (!malla || !margen?.aprueba || !tele?.medidas.eje) return;
        const e = tele.medidas.eje;
        setPilaresTele((ps) => [...ps.filter((p) => !(p.malla === malla.malla && p.fdi === fdi)), { fdi, malla: malla.malla, margen: margen.puntos, eje: e }]);
        setEjeComunTele(null);
    };
    const calcularEjeComunTele = async () => {
        if (pilaresTele.length < 2) return;
        setErrorTele(null);
        // desde la media de los ejes propios (todos hacia oclusal: se dan vuelta los que miran al revés del primero)
        const e0 = pilaresTele[0].eje;
        const s_ = [0, 0, 0];
        for (const p of pilaresTele) { const sg = p.eje[0] * e0[0] + p.eje[1] * e0[1] + p.eje[2] * e0[2] < 0 ? -1 : 1; for (let k = 0; k < 3; k++) s_[k] += sg * p.eje[k]; }
        const n = Math.hypot(...s_);
        const media = s_.map((v) => v / n);
        const r = await pedir<{ aprueba: boolean; avisos: string[]; eje?: number[]; giro_grados?: number; retentiva_mm2?: number; retentiva_eje0_mm2?: number }>('eje_comun_munones', {
            pilares: pilaresTele.map((p) => ({ malla: p.malla, margen: p.margen, fdi: p.fdi })), eje: media });
        if (!r.ok) { setErrorTele(r.error); return; }
        if (!r.resultado.eje) { setErrorTele(r.resultado.avisos.join(' ')); return; }
        const ej = r.resultado.eje;
        const ang = (a: number[]) => (180 / Math.PI) * Math.acos(Math.min(1, Math.abs(a[0] * ej[0] + a[1] * ej[1] + a[2] * ej[2])));
        setEjeComunTele({ eje: ej, detalle: `${pilaresTele.map((p) => `${p.fdi} a ${ang(p.eje).toFixed(1)}°`).join(', ')} de su eje propio · área retentiva ${r.resultado.retentiva_mm2?.toFixed(1)} mm² (con la media de los ejes, ${r.resultado.retentiva_eje0_mm2?.toFixed(1)})` });
        setUsarEjeComun(true); setTele(null);
    };
    const armarModelo = async () => {
        setErrorModelo(null); setModelo(null); setTroquel(null);
        if (!malla) { setErrorModelo('Falta la arcada.'); return; }
        setArmandoModelo(true);
        // el antagonista, si ya está en el Motor, confirma «arriba» cuando no hay corona colocada
        const ant = antagonista && antagonistaCargado.current.has(antagonista.ruta) ? { antagonista: antagonista.archivo.replace(/\.[^.]+$/, '') } : {};
        const r = await pedir<ModeloImprimible>('modelo', { malla: malla.malla, ...ant, ...baseModelo });
        setArmandoModelo(false);
        if (r.ok) setModelo(r.resultado); else setErrorModelo(r.error);
    };

    const cortarTroquel = async () => {
        if (!malla) return;
        setCortandoTroquel(true); setTroquel(null); setMarcandoTroquel(false);
        const c = cotasTroquel;
        const varios = troquelesHechos.length > 0;
        const r = await pedir<TroquelCortado>('troquel', { malla: malla.malla, holgura_mm: c.holgura_mm, fuente: c.fuente,
            ...(varios ? { contornos: [...troquelesHechos.map((h) => h.contorno), contornoTroquel], fdis: [...troquelesHechos.map((h) => h.fdi), fdiTroquel || fdi] }
                       : { contorno: contornoTroquel }),
            dejar_base_mm: c.dejar_base_mm, conicidad_grados: c.conicidad_grados, conicidad_alto_mm: c.conicidad_alto_mm,
            holgura_dinamica: c.dinamica_mm > 0 ? { mm: c.dinamica_mm, desde_mm: c.dinamica_desde_mm, hasta_mm: c.dinamica_hasta_mm } : undefined,
            zanja: c.zanja_ancho_mm > 0 ? { ancho_mm: c.zanja_ancho_mm, profundidad_mm: c.zanja_profundidad_mm } : undefined,
            holgura_vertical_mm: c.dejar_base_mm > 0 && c.holgura_vertical_mm > 0 ? c.holgura_vertical_mm : undefined,
            repisa: c.repisa_ancho_mm > 0 ? { ancho_mm: c.repisa_ancho_mm, bajo_cuello_mm: c.repisa_bajo_cuello_mm } : undefined,
            friccion: c.friccion_barras > 0 ? { barras: c.friccion_barras, ancho_mm: c.friccion_ancho_mm, holgura_mm: c.friccion_holgura_mm,
                desde_mm: c.friccion_desde_mm, hasta_mm: c.friccion_hasta_mm } : undefined,
            pin: c.dejar_base_mm > 0 ? { diametro_mm: c.pin_diametro_mm, holgura_mm: c.pin_holgura_mm, fuente: c.pin_fuente, cantidad: 2,
                ranuras: c.ranuras > 0 ? { cantidad: c.ranuras, profundidad_mm: c.ranura_profundidad_mm, alto_mm: c.ranura_alto_mm } : undefined } : undefined });
        setCortandoTroquel(false);
        setTroquel(r.ok ? r.resultado : { aprueba: false, avisos: [r.error] });
    };

    const armarEnvio = async () => {
        setErrorEnvio(null); setEnvio(null);
        if (!malla) { setErrorEnvio('Falta la arcada.'); return; }
        setEnviando(true);
        const r = await pedir<CasoEnviado>('enviar', { malla: malla.malla, fdi, tipo, puente: !!puenteMedido, ...pedidoLab });
        setEnviando(false);
        if (r.ok) {
            setEnvio(r.resultado);
            // la pantalla del disco (`?pantalla=disco`) ofrece los casos que salieron, para anidarlos juntos
            if (r.resultado.aprueba && r.resultado.destino) {
                let prev: string[] = [];
                try { const x: unknown = JSON.parse(localStorage.getItem('cad.enviados') ?? '[]'); if (Array.isArray(x)) prev = x.filter((d) => typeof d === 'string'); } catch { /* lista rota: se empieza de cero */ }
                localStorage.setItem('cad.enviados', JSON.stringify([r.resultado.destino, ...prev.filter((d) => d !== r.resultado.destino)].slice(0, 30)));
            }
        } else setErrorEnvio(r.error);
    };

    const soltarPuente = () => {
        const a = puenteArmado.current;
        if (a) { a.f.free(); a.solidos.forEach((x) => x.free()); puenteArmado.current = null; }
        setPuenteMedido(null); setEnciaRosaHecha(null); setVerEnciaRosa(false); setErrorEnciaRosa(null);
    };

    const armarEnciaRosa = async () => {
        const a = puenteArmado.current;
        const arcada = tramo ? pilaresPuente.current.find((x) => x.fdi === tramo.orden[0])?.malla : undefined;
        if (!a || !arcada) { setErrorEnciaRosa('Primero hay que armar el puente.'); return; }
        const n = (x: string) => Number(x.replace(',', '.'));
        const cotas: Record<string, unknown> = { cubre_mm: n(enciaRosa.cubre_mm), separacion_mm: n(enciaRosa.separacion_mm), fuente: enciaRosa.fuente };
        if (enciaRosa.papila_mm.trim()) cotas.papila_mm = n(enciaRosa.papila_mm);
        if (enciaRosa.convexa) cotas.base_convexa = true;
        setErrorEnciaRosa(null); setEnciaRosaHecha(null); setArmandoEnciaRosa(true);
        const r = await pedir<EnciaPuente>('encia_puente', { malla: arcada, eje: Array.from(a.eje), piezas: a.piezas, cotas });
        setArmandoEnciaRosa(false);
        if (!r.ok) { setErrorEnciaRosa(r.error); return; }
        setEnciaRosaHecha(r.resultado);
        if (r.resultado.archivo) setVerEnciaRosa(true);
    };

    /** Guarda el pilar actual (el diente de «Corona», con su corona ya en oclusión) para el puente. */
    const guardarPilar = async () => {
        setErrorPuente(null);
        const ctl = controlador.current;
        if (metodo !== 'apex') { setErrorPuente('El puente usa el margen de Apex: volvé a «Margen» y elegí «Apex».'); return; }
        if (!malla?.stl || !ctl || ctl.malla !== malla.malla || !corona?.oclusal || !oclusion?.stl) { setErrorPuente('Falta el margen, la corona o la oclusión de este pilar.'); return; }
        const otros = pilaresPuente.current.filter((x) => x.fdi !== fdi);
        const rs = await geometria();
        const [arc, cor] = await Promise.all([fetch(archivoDelMotor(malla.stl)).then((r) => r.arrayBuffer()), fetch(archivoDelMotor(oclusion.stl)).then((r) => r.arrayBuffer())]);
        // el mismo margen que se ve: los mismos clics, con el mismo imán, sobre la misma malla
        const propio = new rs.ControladorMargen(new Uint8Array(arc));
        for (const [x, y, z] of clics) propio.agregar(x, y, z, true, false);
        pilaresPuente.current.filter((x) => x.fdi === fdi).forEach((x) => x.ctl.free());
        // el puente armado con los pilares de antes ya no es éste: no puede quedar juzgando el paso
        if (puenteArmado.current) { soltarPuente(); setVivo(null); setPasosPuente([]); }
        pilaresPuente.current = [...otros, { fdi, ctl: propio, corona: new Uint8Array(cor), oclusal: new Float32Array(corona.oclusal), malla: malla.malla, stl: malla.stl }];
        setPilaresFdi(pilaresPuente.current.map((x) => x.fdi));
    };

    const quitarPilar = (f: number) => {
        if (puenteArmado.current) { soltarPuente(); setVivo(null); setPasosPuente([]); }
        pilaresPuente.current.filter((x) => x.fdi === f).forEach((x) => x.ctl.free());
        pilaresPuente.current = pilaresPuente.current.filter((x) => x.fdi !== f);
        setPilaresFdi(pilaresPuente.current.map((x) => x.fdi));
    };

    const tramo = tramoDelPuente(pilaresFdi);
    const claveTramo = tramo ? tramo.orden.join('-') + '/' + tramo.ponticos.join('-') : '';
    // el material del fabricante elegido en «Sólido»: sus límites de puente viajan con el plan y el conector depende del largo
    const [fabricante, setFabricante] = useState<MaterialFabricante | null>(null);
    const conectorDe = (m: MaterialFabricante, zona: 'anterior' | 'posterior', unidades: number) => {
        const c = m.conector?.[zona];
        if (!c) return { area_mm2: 0, fuente: '' };
        const d = unidades >= 4 && c.desde4 ? c.desde4 : null;
        return { area_mm2: d ? d.mm2 : c.mm2, fuente: `${c.fuente} (${d ? d.nota : c.nota ?? ''})`.replace(' ()', '') };
    };
    useEffect(() => {
        if (fabricante && tramo) setConectorPuente(conectorDe(fabricante, fdi % 10 <= 3 ? 'anterior' : 'posterior', tramo.orden.length + tramo.ponticos.length));
    }, [claveTramo, fabricante]); // eslint-disable-line react-hooks/exhaustive-deps

    // el tramo, validado por el Motor (las mismas reglas que el odontograma del plan)
    useEffect(() => {
        setPlanPuente(null);
        if (!tramo) return;
        // las unidades en orden de la arcada, cada una unida a la anterior y a la siguiente
        const seq = tramo.orden.flatMap((f, k) => [{ fdi: f, tipo: 'pilar' }, ...(tramo.tramos[k] ?? []).map((x) => ({ fdi: x, tipo: 'pontico' }))]);
        const material = fabricante ? { nombre: fabricante.nombre, fuente: fabricante.puente?.fuente ?? 'instrucciones del fabricante', puente: fabricante.puente } : null;
        const unidades = seq.map((u, k) => ({ ...u, material, conectado_a: [seq[k - 1]?.fdi, seq[k + 1]?.fdi].filter((x): x is number => x !== undefined) }));
        let sigue = true;
        void pedir<PlanUnidades>('plan_unidades', { unidades })
            .then((r) => { if (sigue) { if (r.ok) setPlanPuente(r.resultado); else setErrorPuente(r.error); } });
        return () => { sigue = false; };
    }, [claveTramo, fabricante]); // eslint-disable-line react-hooks/exhaustive-deps

    const armarElPuente = async () => {
        setErrorPuente(null); setPasosPuente([]);
        if (!tramo || !planPuente?.aprueba || !antagonista) { setErrorPuente('Faltan los pilares, un tramo que el Motor apruebe o el antagonista.'); return; }
        if (!conectorPuente.fuente.trim() || (enciaPuente.usar && !enciaPuente.fuente.trim())) { setErrorPuente('Falta la fuente del conector (o la de la separación sobre la encía).'); return; }
        if (esculpidor.current) { esculpidor.current.free(); esculpidor.current = null; setModoEsculpir(null); }
        soltarPuente(); setVivo(null);
        const pp = tramo.orden.map((f) => pilaresPuente.current.find((x) => x.fdi === f)!);
        const pasos: PasoPuente[] = [];
        const anota = (x: PasoPuente) => { pasos.push(x); setPasosPuente([...pasos]); return x.ok; };
        setArmandoPuente(true);
        let enciaCtl: ControladorMargen | null = null;
        try {
            const rs = await geometria();
            if (enciaPuente.usar) enciaCtl = new rs.ControladorMargen(new Uint8Array(await (await fetch(archivoDelMotor(pp[0].stl))).arrayBuffer()));
            const a = await armarPuente(rs, {
                pilares: pp, tramos: tramo.tramos,
                cotas: { espaciador_mm: material.espaciador_um / 1000, margen_mm: material.margen_um / 1000, rampa_mm: material.rampa_mm,
                    espesor_mm: material.espesor_mm, incremento_oclusal_mm: material.incremento_oclusal_mm, fresa_mm: material.fresa_mm, fuente: fuenteDelMaterial(material) },
                conector: conectorPuente,
                distancias: { antagonista_mm: distancias.antagonista_um / 1000, vecino_mm: distancias.vecino_um / 1000,
                    entrada_vecino_mm: distancias.entrada_um / 1000, fuente: distancias.fuente },
                antagonista: antagonista.archivo.replace(/\.[^.]+$/, ''),
                encia: enciaCtl ? { ctl: enciaCtl, malla: pp[0].malla, separacion_mm: enciaPuente.separacion_mm, fuente: enciaPuente.fuente } : undefined,
            }, anota);
            if (a) {
                puenteArmado.current = a;
                setPuenteMedido(a.medido);
                setVivo({ posiciones: new Float32Array(a.f.posiciones), indices: new Uint32Array(a.f.indices), version: Date.now() });
            }
        } catch (e) {
            anota({ titulo: 'Puente', ok: false, detalle: e instanceof Error ? e.message : String(e) });
        } finally {
            enciaCtl?.free();
            setArmandoPuente(false);
        }
    };

    /** Una herramienta de Apex sobre la cáscara actual; la nueva se vuelve a medir entera (no se confía en la anterior). */
    /** El canal del tornillo por el eje de inserción y el centro del margen (PROPUESTA: el eje del implante lo confirma
     *  el técnico). Empieza 2 mm por debajo del margen, para que cruce el intradós entero. */
    // el implante de esta pieza en el proyecto del otro CAD, si trae su posición en coordenadas del escaneo
    const implanteProyecto = catalogo?.proyecto?.implantes.find((i) => i.fdi === fdi && i.eje && i.plataforma) ?? null;
    useEffect(() => { setAnclaje(null); setErrorAnclaje(null); setAnclajePunto(null); }, [solido]);
    const armarAnclaje = async () => {
        if (!malla) return;
        const n = (x: string) => Number(x.replace(',', '.'));
        setErrorAnclaje(null); setAnclaje(null); setArmando(true);
        const r = await pedir<AnclajeDisenado>('anclaje', {
            malla: malla.malla,
            ...(anclajeCfg.lado === 'punto' ? { punto: anclajePunto } : { lado: anclajeCfg.lado, altura_sobre_margen_mm: n(anclajeCfg.alto) }),
            cotas: { diametro_bola_mm: n(anclajeCfg.bola), diametro_cuello_mm: n(anclajeCfg.cuello), largo_cuello_mm: n(anclajeCfg.largo),
                     separacion_reborde_mm: n(anclajeCfg.separacion), fuente: anclajeCfg.fuente },
            ...(antagonista && antagonistaCargado.current.has(antagonista.ruta) ? { antagonista: antagonista.archivo.replace(/\.[^.]+$/, '') } : {}),
        });
        setArmando(false);
        if (r.ok) setAnclaje(r.resultado); else setErrorAnclaje(r.error);
    };

    const abrirCanal = () => {
        if (!margen?.puntos.length || !corona?.oclusal) return;
        const d = Number(canal.diametro.replace(',', '.'));
        let origen: number[], w: number[];
        if (implanteProyecto) {
            // desde 1 mm bajo la plataforma, por el eje del implante
            w = implanteProyecto.eje!; const p = implanteProyecto.plataforma!;
            origen = [p[0] - w[0], p[1] - w[1], p[2] - w[2]];
        } else {
            const c = margen.puntos.reduce((a, p) => [a[0] + p[0], a[1] + p[1], a[2] + p[2]], [0, 0, 0]).map((x) => x / margen.puntos.length);
            w = corona.oclusal;
            origen = [c[0] - 2 * w[0], c[1] - 2 * w[1], c[2] - 2 * w[2]];
        }
        void herramienta((s) => {
            const n = s.chimenea(origen[0], origen[1], origen[2], w[0], w[1], w[2], d, canal.fuente);
            canalDe.current.set(n, { origen, eje: [...w], diametro_mm: d, fuente: canal.fuente });
            return n;
        });
    };

    const herramienta = async (f: (s: Solido) => Solido) => {
        const s = cascara.current;
        if (!s) return;
        setErrorSolido(null);
        setArmando(true);
        try {
            const n = f(s);
            const c = canalDe.current.get(s);
            if (c && !canalDe.current.has(n)) canalDe.current.set(n, c);
            await medirCascara(n);
        }
        catch (e) { setErrorSolido(e instanceof Error ? e.message : String(e)); }
        finally { setArmando(false); }
    };

    useEffect(() => {
        const s = cascara.current;
        // sin `solido` la cáscara se está rearmando: medir la vieja sería pintar (y pedirle al Motor) algo que ya no está
        if (activo !== 'solido' || !inspeccion || !s || !solido || esculpidor.current) {
            setResumenMapa(null);
            if (!esculpidor.current) setVivo((v) => (v?.colores ? null : v));
            return;
        }
        let sigue = true;
        void (async () => {
            const rs = await geometria();
            const pos = s.posiciones, ind = s.indices;
            let val: Float32Array, color: (v: number) => [number, number, number], resumen: string;
            const finitos = (a: Float32Array) => Array.from(a).filter(Number.isFinite);
            if (inspeccion === 'espesor') {
                val = rs.mapa_espesor(pos, ind);
                const min = material.espesor_mm, f = finitos(val);
                // por debajo del mínimo del material (declarado con su fuente) va en rojo; arriba, degradé hasta +1 mm
                color = (v) => (Number.isNaN(v) ? [0.5, 0.5, 0.5] : v < min ? [0.95, 0.2, 0.2] : gradiente((v - min) / 1.0));
                resumen = `${f.filter((v) => v < min).length} de ${val.length} vértices bajo ${min} mm · mínimo ${Math.min(...f).toFixed(2)} mm · ${val.length - f.length} sin dato (gris)`;
            } else if (inspeccion === 'munon') {
                // LAS RETENCIONES DEL MUÑÓN contra el eje de esta cáscara: el muñón lo corta el Motor por el margen
                // (`retencion_pilar`, el mismo del puente) y el ángulo por cara sale acá, así que cada toque del eje lo
                // vuelve a pintar. La conicidad por sector y su aviso son los del Motor, tal cual.
                if (!malla || !margen) { setResumenMapa('Falta el margen.'); return; }
                // el eje se lee ANTES de esperar al Motor: si mientras tanto se rearma la cáscara, ésta ya se liberó
                const ejeS = Array.from(s.eje);
                const r = await pedir<{ aprueba: boolean; medido: boolean; avisos: string[]; munon?: { posiciones: number[]; indices: number[] };
                    conicidad?: { sectores: number; retentivos: number; min_grados: number }; referencia?: string }>('retencion_pilar', {
                    malla: malla.malla, margen: margen.puntos, eje: ejeS, fdi, malla_munon: true });
                if (!r.ok || !r.resultado.munon) { setResumenMapa(r.ok ? r.resultado.avisos.join(' ') : r.error); return; }
                const mp = new Float32Array(r.resultado.munon.posiciones), mi = new Uint32Array(r.resultado.munon.indices);
                if (!sigue) return;
                val = rs.mapa_socavado(mp, mi, new Float32Array(ejeS));
                color = (v) => (v < 0 ? [0.95, 0.25 + 0.5 * Math.max(0, 1 + v / 15), 0.2] : gradiente(v / 90));
                const c = r.resultado.conicidad;
                resumen = (c ? `${c.retentivos} de ${c.sectores} sectores de la pared retienen contra este eje (la más cerrada, ${c.min_grados.toFixed(1).replace('.', ',')}°). ` : '')
                    + r.resultado.avisos.join(' ') + (r.resultado.referencia ? ` Referencia: ${r.resultado.referencia}.` : '');
                if (!sigue) return;
                const colM = new Float32Array(val.length * 3);
                val.forEach((v, i) => colM.set(color(v), 3 * i));
                setVivo({ posiciones: mp, indices: mi, version: Date.now(), colores: colM });
                setResumenMapa(resumen);
                return;
            } else if (inspeccion === 'movimientos') {
                // la holgura mínima de cada vértice en todo el recorrido del articulador, contra la de contacto de los
                // dientes del paciente: por debajo (rojo) la pieza se mete donde ellos no la dejan. Lo que aprueba lo dice
                // el Motor en el panel.
                const h = articulador?.de === s ? articulador.r.restauracion?.holgura_dinamica_min : undefined;
                if (!h || h.length * 3 !== pos.length) { setResumenMapa('Simulá los movimientos en «Articulador virtual» con esta pieza.'); return; }
                const c0 = articulador!.r.holgura_de_contacto_mm, tol = articulador!.r.tolerancia_contacto_mm;
                val = new Float32Array(h.map((x) => (x == null ? NaN : x - c0)));
                // magenta: más metida que la tolerancia de contacto del Motor (lo que él llama interferencia); el resto,
                // el degradé de distancia de los demás mapas (rojo = tocando)
                color = (v) => (Number.isNaN(v) ? [0.5, 0.5, 0.5] : v < -tol ? [0.85, 0.15, 0.75] : gradiente(Math.max(0, v) / 1.0));
                const n = finitos(val).filter((v) => v < -tol).length;
                resumen = `holgura mínima en el recorrido: ${Math.min(...finitos(val)).toFixed(2).replace('.', ',')} mm respecto del contacto de los dientes · ${n} vértices se meten más de ${(tol * 1000).toFixed(0)} µm (magenta)`;
            } else if (inspeccion === 'socavado') {
                val = rs.mapa_socavado(pos, ind, s.eje);
                // el signo es geometría, no un umbral: < 0° la cara mira contra el eje de inserción (retiene)
                color = (v) => (v < 0 ? [0.95, 0.25 + 0.5 * Math.max(0, 1 + v / 15), 0.2] : gradiente(v / 90));
                resumen = `${((100 * Array.from(val).filter((v) => v < 0).length) / val.length).toFixed(0)} % de la superficie retentiva contra el eje de inserción de la cáscara (incluye el intradós, que mira hacia el muñón)`;
            } else {
                if (!antagonista) { setResumenMapa('No hay antagonista en el caso.'); return; }
                if (antagonistaStl.current?.ruta !== antagonista.ruta) {
                    const r = await pedir<MallaAbierta>('abrir_malla', { ruta: antagonista.ruta });
                    if (!r.ok || !r.resultado.stl) { setResumenMapa(r.ok ? 'El antagonista no trajo STL.' : r.error); return; }
                    antagonistaStl.current = { ruta: antagonista.ruta, bytes: new Uint8Array(await (await fetch(archivoDelMotor(r.resultado.stl))).arrayBuffer()) };
                }
                val = rs.mapa_distancia(pos, ind, antagonistaStl.current.bytes);
                color = (v) => gradiente(v / 1.0);
                resumen = `distancia mínima al antagonista ${Math.min(...finitos(val)).toFixed(2)} mm (sin signo: si se mete lo dice «Antagonista, después de la cáscara»)`;
            }
            if (!sigue) return;
            const col = new Float32Array(val.length * 3);
            val.forEach((v, i) => col.set(color(v), 3 * i));
            setVivo({ posiciones: pos, indices: ind, version: Date.now(), colores: col });
            setResumenMapa(resumen);
        })();
        return () => { sigue = false; };
    }, [activo, inspeccion, solido, articulador]); // eslint-disable-line react-hooks/exhaustive-deps

    // ── esculpir ────────────────────────────────────────────────────────────────────────────────────────────────
    const empezarEsculpido = async (modo: 0 | 1 | 2 | 3 | 4 | 5 | 6 | 'morph' | 'mover' | 'zonas' | 'tirar' | 'disco') => {
        setModoEsculpir(modo);
        if (esculpidor.current || !cascara.current) return;
        const rs = await geometria();
        const e = new rs.Esculpidor(cascara.current);
        esculpidor.current = e;
        setVivo({ posiciones: e.posiciones, indices: e.indices, version: 0 });
        setTrazos(0); setRehechos(0);
        if (fijar.cuspides || fijar.ecuador) pintarFijos(fijar);
    };
    /** Los colores de la pieza viva: marfil; lo que se tira, verde según su peso (la banda elástica se ve degradada); lo
     *  pintado quieto, rojo; lo fijo, ámbar encima de todo. Sin nada de eso, sin colores. */
    const colorear = () => {
        const e = esculpidor.current;
        if (!e) return;
        const wf = e.pesos_fijos, wt = e.pesos_tirar, q = e.pintado_quieto, el = e.pintado_elastico;
        const n = e.posiciones.length / 3;
        const col = wf.length || wt.length ? new Float32Array(n * 3) : null;
        if (col) for (let i = 0; i < n; i++) {
            let c = [0.93, 0.91, 0.86];
            const t = wt[i] ?? 0;
            if (t > 0) c = [c[0] + (0.25 - c[0]) * t, c[1] + (0.72 - c[1]) * t, c[2] + (0.42 - c[2]) * t];
            if (el[i] && t < 1) c = [c[0] + (0.95 - c[0]) * 0.55, c[1] + (0.82 - c[1]) * 0.55, c[2] + (0.25 - c[2]) * 0.55];
            if (q[i]) c = [0.88, 0.3, 0.28];
            const f = wf[i] ?? 0;
            if (f > 0) c = [c[0] + (0.96 - c[0]) * f, c[1] + (0.62 - c[1]) * f, c[2] + (0.12 - c[2]) * f];
            col.set(c, 3 * i);
        }
        setVivo((v) => v && { ...v, colores: col, version: v.version + 1 });
    };
    const pintarFijos = (f: typeof fijar) => {
        const e = esculpidor.current;
        if (!e) return;
        const pts = e.fijar(f.cuspides, f.ecuador);
        setFijados(f.cuspides || f.ecuador ? pts.length / 3 : null);
        colorear();
    };
    const cambiarFijar = (f: typeof fijar) => { setFijar(f); pintarFijos(f); };
    /** Un dibujo por cuadro como mucho: un arrastre manda decenas de toques por segundo. */
    const redibujar = () => {
        if (cuadroPendiente.current) return;
        cuadroPendiente.current = true;
        requestAnimationFrame(() => {
            cuadroPendiente.current = false;
            const e = esculpidor.current;
            if (e) setVivo((v) => v && { posiciones: e.posiciones, indices: v.indices, version: v.version + 1, colores: v.colores });
        });
    };
    /** Shift invierte como en el pincel de cera de los CAD de laboratorio: Agregar ↔ Quitar, y Suavizar → Aplanar. */
    const modoConTeclas = (m: 0 | 1 | 2 | 3 | 4 | 5 | 6, shift: boolean): 0 | 1 | 2 | 3 | 4 | 5 | 6 => (!shift ? m : m === 0 ? 1 : m === 1 ? 0 : m === 2 ? 3 : m);
    const tocarEsculpido = (p: [number, number, number] | null, q: [number, number, number], inicio: boolean, teclas: { shift: boolean; ctrl: boolean }) => {
        const e = esculpidor.current;
        if (!e || modoEsculpir === null || modoEsculpir === 'mover' || modoEsculpir === 'zonas') return;
        try {
            if (modoEsculpir === 'disco') {
                // un clic coloca el disco (sin arrastrar: lo demás es con los controles)
                if (inicio && p) { e.disco_colocar(p[0], p[1], p[2]); setDisco({ ...DISCO0, colocado: true }); setTrazos(e.trazos); setRehechos(0); }
                return;
            }
            if (modoEsculpir === 'tirar') {
                if (subTirar === 'tirar') {
                    // cada arrastre es un tirón nuevo desde donde quedó; con Shift, sólo a lo largo de la normal media
                    if (inicio) { e.soltar_tirar(); tomado.current = q; }
                    else if (tomado.current) e.tirar(q[0] - tomado.current[0], q[1] - tomado.current[1], q[2] - tomado.current[2], teclas.shift);
                    redibujar();
                } else if (p) {
                    // Shift invierte: lo que se mueve ↔ lo quieto
                    const tipo = subTirar === 'borrar' ? 2 : subTirar === 'elastico' ? 3 : (subTirar === 'movil') !== teclas.shift ? 1 : 0;
                    setPintados(e.pintar(p[0], p[1], p[2], pincel.radio, tipo));
                    colorear();
                }
                return;
            }
            if (modoEsculpir === 'morph') {
                // con Shift, el morph tira sólo a lo largo de la normal (sube o baja sin correr la superficie de costado)
                if (inicio && p) { e.morph_tomar(p[0], p[1], p[2], Math.max(0.5, pincel.radio * 2)); tomado.current = q; }
                else if (tomado.current) e.morph_mover(q[0] - tomado.current[0], q[1] - tomado.current[1], q[2] - tomado.current[2], teclas.shift);
            } else {
                if (inicio) { e.empezar_trazo(); setRehechos(0); }
                if (p) {
                    // Ctrl (o Cmd) con Agregar: primero más triángulos bajo el pincel, para que lo agregado no salga facetado
                    if (teclas.ctrl && modoEsculpir === 0) e.pincel(p[0], p[1], p[2], 6, pincel.radio, 0);
                    e.pincel(p[0], p[1], p[2], modoConTeclas(modoEsculpir, teclas.shift), pincel.radio, pincel.fuerza);
                }
            }
            redibujar();
        } catch (err) { setErrorSolido(err instanceof Error ? err.message : String(err)); }
    };
    /** Mover/girar/escalar: valores ABSOLUTOS desde la cáscara de cuando se empezó (el Rust no los acumula). */
    const transformar = (nuevo: typeof transf) => {
        setTransf(nuevo);
        const e = esculpidor.current;
        if (!e) return;
        try { e.transformar(nuevo.tx, nuevo.ty, nuevo.tz, 0, 0, nuevo.rz, nuevo.ancho, nuevo.ancho, nuevo.alto); redibujar(); setTrazos(e.trazos); }
        catch (err) { setErrorSolido(err instanceof Error ? err.message : String(err)); }
    };
    const modelarZonas = (nuevo: typeof zonas) => {
        setZonas(nuevo);
        setAbrasionMm(0);
        const e = esculpidor.current;
        if (!e) return;
        try { e.zonas(nuevo.cuspides, nuevo.fosa, nuevo.ecuador); redibujar(); setTrazos(e.trazos); }
        catch (err) { setErrorSolido(err instanceof Error ? err.message : String(err)); }
    };
    const abradir = (mm: number) => {
        setAbrasionMm(mm);
        setZonas(ZONAS0);
        const e = esculpidor.current;
        if (!e) return;
        // en los anteriores (unidades 1 a 3) se aplana todo el borde incisal; en los posteriores, las puntas de las cúspides
        try { setPuntasAbrasion(e.abrasion(mm, fdi % 10 <= 3)); redibujar(); setTrazos(e.trazos); }
        catch (err) { setErrorSolido(err instanceof Error ? err.message : String(err)); }
    };
    const cortarDisco = (nuevo: typeof DISCO0) => {
        const e = esculpidor.current;
        if (!e) return;
        try { const [c, f] = e.disco(nuevo.profundidad, nuevo.a, nuevo.b, nuevo.radio); setDisco({ ...nuevo, colocado: true, cortados: c, frenados: f }); redibujar(); }
        catch (err) { setErrorSolido(err instanceof Error ? err.message : String(err)); }
    };
    const fijarTransformacion = () => { esculpidor.current?.fijar_transformacion(); setTransf(TRANSF0); setZonas(ZONAS0); setAbrasionMm(0); setDisco({ ...DISCO0, colocado: false }); };
    const soltarEsculpido = () => { esculpidor.current?.morph_soltar(); tomado.current = null; setTrazos(esculpidor.current?.trazos ?? 0); };
    const cambiarBanda = (mm: number) => { setBanda(mm); try { esculpidor.current?.banda(mm); colorear(); } catch (err) { setErrorSolido(err instanceof Error ? err.message : String(err)); } };
    const limpiarPintura = () => { esculpidor.current?.limpiar_pintura(); setPintados(0); colorear(); };
    /** Shift + rueda: el radio del pincel de a 0,1 mm, entre 0,5 y 4 (el rango del control). */
    const ruedaEsculpido = (sube: boolean) => setPincel((x) => ({ ...x, radio: Math.round(Math.min(4, Math.max(0.5, x.radio + (sube ? 0.1 : -0.1))) * 10) / 10 }));
    const deshacerEsculpido = () => { if (esculpidor.current?.deshacer()) { redibujar(); setTrazos(esculpidor.current.trazos); setRehechos(esculpidor.current.rehechos); setTransf(TRANSF0); setZonas(ZONAS0); setAbrasionMm(0); setDisco({ ...DISCO0, colocado: false }); } };
    /** RECORTAR CONTRA LOS VECINOS Y EL ANTAGONISTA, con las distancias del paso de oclusión (las que tienen fuente). */
    const recortarEsculpido = async () => {
        const e = esculpidor.current;
        if (!e || !malla?.stl) return;
        if (!distancias.fuente.trim()) { setRecorte('Faltan las distancias con su fuente (paso Oclusión).'); return; }
        try {
            if (entornoCargado.current !== e) {
                setRecorte('Cargando los vecinos y el antagonista…');
                const arc = new Uint8Array(await (await fetch(archivoDelMotor(malla.stl))).arrayBuffer());
                if (antagonista && antagonistaStl.current?.ruta !== antagonista.ruta) {
                    const r = await pedir<MallaAbierta>('abrir_malla', { ruta: antagonista.ruta });
                    if (r.ok && r.resultado.stl) antagonistaStl.current = { ruta: antagonista.ruta, bytes: new Uint8Array(await (await fetch(archivoDelMotor(r.resultado.stl))).arrayBuffer()) };
                }
                e.entorno(arc, antagonista && antagonistaStl.current ? antagonistaStl.current.bytes : new Uint8Array());
                entornoCargado.current = e;
            }
            const [mov, fren, sv, sa] = e.recortar(distancias.vecino_um / 1000, distancias.antagonista_um / 1000);
            redibujar(); setTrazos(e.trazos); setRehechos(0);
            setRecorte(mov === 0 ? 'No había nada más cerca que las distancias: no se recortó nada.'
                : `Recortó ${mov} vértices${fren ? `; el espesor mínimo frenó ${fren}` : ''}${sv + sa ? ` y quedan ${sv + sa} más cerca de lo pedido (los frena el espesor mínimo: ${sv} con los vecinos, ${sa} con el antagonista)` : ''}.`);
        } catch (err) { setErrorSolido(err instanceof Error ? err.message : String(err)); }
    };
    const rehacerEsculpido = () => { if (esculpidor.current?.rehacer()) { redibujar(); setTrazos(esculpidor.current.trazos); setRehechos(esculpidor.current.rehechos); setTransf(TRANSF0); setZonas(ZONAS0); setAbrasionMm(0); setDisco({ ...DISCO0, colocado: false }); } };
    // Ctrl/Cmd+Z deshace y Ctrl/Cmd+Y (o Shift+Ctrl+Z) rehace, mientras se esculpe y fuera de un campo de texto
    useEffect(() => {
        if (modoEsculpir === null) return;
        const tecla = (ev: KeyboardEvent) => {
            if (!(ev.ctrlKey || ev.metaKey) || (ev.target as HTMLElement)?.closest?.('input, textarea, select')) return;
            const k = ev.key.toLowerCase();
            if (k === 'z' && !ev.shiftKey) { ev.preventDefault(); deshacerEsculpido(); }
            else if (k === 'y' || (k === 'z' && ev.shiftKey)) { ev.preventDefault(); rehacerEsculpido(); }
        };
        window.addEventListener('keydown', tecla);
        return () => window.removeEventListener('keydown', tecla);
    }, [modoEsculpir]); // eslint-disable-line react-hooks/exhaustive-deps
    /** La cáscara esculpida vuelve a ser LA cáscara, y se mide entera de nuevo (espesor, cemento, antagonista). */
    const terminarEsculpido = async () => {
        const e = esculpidor.current;
        if (!e) return;
        const s = e.terminar();
        e.free(); esculpidor.current = null;
        setModoEsculpir(null); setVivo(null); setTransf(TRANSF0); setZonas(ZONAS0); setFijados(null);
        setArmando(true);
        try { await medirCascara(s); } finally { setArmando(false); }
    };
    // ── VARIAS CORONAS A LA VEZ ──────────────────────────────────────────────────────────────────────────────────
    const hechas = useMemo(() => new Set((piezasArcada?.guardadas ?? []).map((g) => g.fdi)), [piezasArcada]);
    const fotoDeAhora = (vistas: Partial<Record<'corona' | 'oclusion' | 'solido', string>>): FotoPieza => ({
        margen, clics, forma, cuspides, giro, contactos: contactosMano,
        corona: corona && vistas.corona ? { ...corona, archivo: vistas.corona } : corona,
        oclusion: oclusion && vistas.oclusion ? { ...oclusion, archivo: vistas.oclusion } : oclusion,
        solido: solido && vistas.solido ? { ...solido, archivo: vistas.solido } : solido,
        listos: [...listos],
    });
    const pedirPiezas = async (args: Record<string, unknown>) => {
        if (!malla) return null;
        setErrorPiezas(null); setCambiandoPieza(true);
        const antes = new Set(fotos.current.keys());
        const r = await pedir<PiezasArcada>('piezas', { malla: malla.malla, ...args });
        setCambiandoPieza(false);
        if (!r.ok) { setErrorPiezas(r.error); return null; }
        if (!r.resultado.aprueba) { setErrorPiezas(r.resultado.avisos.join(' ')); return null; }
        // la que el Motor acaba de guardar (la de ahora): su foto, con los archivos que copió
        const nueva = r.resultado.guardadas?.find((g) => !antes.has(g.fdi));
        if (nueva) fotos.current.set(nueva.fdi, fotoDeAhora(nueva.vistas));
        setPiezasArcada(r.resultado);
        return { r: r.resultado, nueva: nueva?.fdi ?? null };
    };
    const soltarPieza = () => {
        descartarEsculpido(); cascara.current?.free(); cascara.current = null;
        setClics([]); setMargen(null); setCorona(null); setOclusion(null); setSolido(null);
        setErrorOclusion(null); setErrorSolido(null); setEnvio(null); setMapa(null);
    };
    const otraPieza = async () => {
        const x = await pedirPiezas({ accion: 'guardar' });
        if (!x || x.nueva === null) return;
        soltarPieza();
        // la siguiente: la de al lado, en el mismo cuadrante, que la biblioteca traiga y no esté hecha
        const ya = new Set([...(x.r.guardadas ?? []).map((g) => g.fdi)]);
        const hay = new Set((biblioteca?.coronas ?? []).map((c) => c.fdi));
        const q = Math.floor(x.nueva / 10), u = x.nueva % 10;
        const sig = [u - 1, u + 1, u - 2, u + 2].filter((k) => k >= 1 && k <= 8).map((k) => q * 10 + k).find((f) => !ya.has(f) && hay.has(f));
        if (sig) setFdi(sig);
        setListos((l) => new Set([...l].filter((p) => p === 'caso')));
        setActivo('margen');
    };
    const abrirPieza = async (f: number) => {
        const x = await pedirPiezas({ accion: 'abrir', fdi: f });
        const foto = fotos.current.get(f);
        if (!x || !foto) return;
        fotos.current.delete(f);
        descartarEsculpido(); cascara.current?.free(); cascara.current = null;
        restaurado.current = { giro: foto.giro, contactos: foto.contactos };
        clicsRestaurados.current = foto.clics;
        setClics(foto.clics); setMargen(foto.margen); setCorona(foto.corona); setOclusion(foto.oclusion); setSolido(foto.solido);
        setForma(foto.forma); setCuspides(foto.cuspides); setFdi(f); setEnvio(null); setMapa(null);
        setListos(new Set(foto.listos));
        // al paso más avanzado que tenía: volver a «Corona» la coloca de nuevo (y descarta la oclusión y el sólido)
        setActivo(foto.solido ? 'solido' : foto.oclusion ? 'oclusion' : 'corona');
    };
    const borrarPieza = async (f: number) => {
        if (!window.confirm(`¿Descartar el ${f}? Deja de estar en el caso y de contar como vecino del ajuste.`)) return;
        if (await pedirPiezas({ accion: 'borrar', fdi: f })) fotos.current.delete(f);
    };

    const descartarEsculpido = () => { esculpidor.current?.free(); esculpidor.current = null; setModoEsculpir(null); setVivo(null); setTransf(TRANSF0); setZonas(ZONAS0); setFijados(null); };

    const paso = PASOS.find((p) => p.id === activo)!;
    // UNA CARILLA NO LLEVA CORONA DE BIBLIOTECA NI AJUSTE DE CONTACTOS: copia el Pre-Op. Esos dos pasos quedan «no aplica»
    // y no bloquean «Sólido»; antes había que colocar y confirmar una corona que después no se usaba.
    const noAplica: ReadonlySet<PasoCadId> = useMemo(() => new Set<PasoCadId>(tipo === 'carilla' || tipo === 'perno' || tipo === 'telescopica' ? ['corona', 'oclusion'] : []), [tipo]);
    const listosEf = useMemo(() => new Set<PasoCadId>([...listos, ...noAplica]), [listos, noAplica]);
    const bloqueo = useMemo(() => motivoBloqueo(paso, listosEf), [paso, listosEf]);
    const resMargen = resultadoDelMargen(margen, clics.length, !!malla, trazando);
    if (errorMargen) resMargen.avisos = [errorMargen, ...resMargen.avisos];
    const res = bloqueo ? null
        : activo === 'caso' ? resultadoDelCaso(catalogo)
            : activo === 'margen' ? resMargen
                : activo === 'corona'
                    ? resultadoDeLaCorona(corona, !!margen?.aprueba, colocando, !!antagonista)
                    : activo === 'oclusion'
                    ? resultadoDeLaOclusion(oclusion, !!corona?.stl, ajustando, errorOclusion)
                    : activo === 'solido' && tipo === 'perno'
                        ? resultadoDelPerno(perno, !!margen?.aprueba, armandoPerno, errorPerno)
                    : activo === 'solido' && tipo === 'telescopica'
                        ? resultadoDeLaTelescopica(tele, !!margen?.aprueba, armandoTele, errorTele)
                    : activo === 'solido'
                        ? (puenteMedido ? resultadoDelPuente(puenteMedido, tramo?.orden ?? []) : resultadoDelSolido(solido, tipo === 'carilla' ? !!margen?.aprueba : !!corona?.stl, armando, errorSolido, tipo === 'carilla'))
                        : activo === 'modelo'
                        ? (() => {
                            const r = resultadoDelModelo(modelo, !!malla, armandoModelo, errorModelo);
                            return troquel ? { aprueba: r.aprueba && troquel.aprueba, avisos: [...r.avisos, ...troquel.avisos], cotas: [...r.cotas, ...cotasDelTroquel(troquel)] } : r;
                        })()
                        : resultadoDelEnvio(envio, enviando, errorEnvio);

    const confirmar = () => {
        setListos((s) => new Set(s).add(activo));
        const sig = PASOS.slice(PASOS.findIndex((p) => p.id === activo) + 1).find((p) => !noAplica.has(p.id));
        if (sig) setActivo(sig.id);
    };

    const progreso: Progreso = {
        archivos: !!catalogo && catalogo.identificadas.length + catalogo.sin_identificar.length > 0,
        arcadaAbierta: !!malla,
        anclajes: clics.length,
        margenAprueba: !!margen?.aprueba,
        piezaDeclarada: giro !== null,
        coronaColocada: !!corona?.archivo,
        contactosAjustados: !!oclusion,
        fuenteMaterial: fuenteDelMaterial(material).length > 0,
        solidoGenerado: !!solido,
        solidoAprueba: !!solido?.aprueba,
        pernoArmado: !!perno,
        telescopicaArmada: !!tele,
        anclajeArmado: !!anclaje,
        modeloArmado: !!modelo,
        troquelCortado: !!troquel,
        pedidoCompleto: !!(pedidoLab.material && pedidoLab.color.trim()),
        casoEnviado: !!envio?.aprueba,
        confirmados: listos,
    };

    return (
        <div className={`estudio${oscuro ? ' oscuro' : ''} fixed inset-0 z-40 bg-app text-body flex flex-col`}>
            <header data-tour="cabecera" className="entra relative z-20 mx-4 mt-2.5 h-[48px] rounded-[18px] flex items-center gap-3 pl-3 pr-4 text-white overflow-hidden shrink-0"
                    style={{ background: 'linear-gradient(120deg, #0a2b74 0%, #0d3d9e 45%, #1d5fd6 100%)', boxShadow: '0 12px 30px -12px rgb(13 61 158 / 0.6)' }}>
                {/* brillo de la barra: una mancha de luz que la vuelve superficie y no franja plana */}
                <div className="pointer-events-none absolute -top-16 right-24 w-72 h-40 rounded-full bg-sky-300/25 blur-3xl" />
                <div className="pointer-events-none absolute -bottom-20 left-40 w-64 h-40 rounded-full bg-indigo-300/20 blur-3xl" />
                <img src="/marca/logo-blanco.svg" alt="DentalCore" className="relative h-[22px] w-auto ml-1 select-none" draggable={false} />
                <span className="relative px-2 h-[22px] grid place-items-center rounded-md bg-white text-[#0d3d9e] text-[11px] font-extrabold tracking-wider">CAD</span>
                <span className="relative material-symbols-outlined text-base text-white/50 ml-1">chevron_right</span>
                <span className="relative min-w-0 text-[14px] font-semibold text-white/85 truncate">
                    {abierta ? `${abierta.etiqueta} · ${abierta.archivo}` : 'Sin caso abierto'}
                </span>
                <div className="flex-1 min-w-2" />
                {abierta && <EnlaceDentalCore />}
                <button id="boton-buscar" onClick={() => window.dispatchEvent(new Event(EVENTO_BUSCAR))} title="Buscar en los menús (⌘K / Ctrl+K)"
                        className="flex items-center gap-1.5 pl-2.5 pr-2.5 h-[30px] shrink-0 whitespace-nowrap rounded-full text-[12px] font-bold ring-1 bg-white/12 ring-white/25 hover:bg-white/20">
                    <span className="material-symbols-outlined text-[17px]">search</span>
                    <span className="hidden xl:inline">Buscar</span>
                </button>
                <MenuTrabajos />
                <button data-tour="guia" onClick={() => cambiarTour(tour === 'guia' ? null : 'guia')}
                        title="La guía del paso: qué hacer, para qué sirve, conceptos y errores frecuentes"
                        className={`relative flex items-center gap-1.5 pl-2.5 pr-3 h-[30px] shrink-0 whitespace-nowrap rounded-full text-[12px] font-bold ring-1 ${
                            tour === 'guia' ? 'bg-white text-[#0d3d9e] ring-white' : 'bg-white/12 ring-white/25 hover:bg-white/20'}`}>
                    <span className="material-symbols-outlined text-[17px]">school</span>
                    Guía
                </button>
                <button id="reportar" onClick={() => setReportando(true)} title="Reportar un error o sugerir una mejora: el CAD es de código abierto"
                        className="relative flex items-center gap-1.5 pl-2.5 pr-3 h-[30px] shrink-0 whitespace-nowrap rounded-full text-[12px] font-bold ring-1 bg-white/12 ring-white/25 hover:bg-white/20">
                    <span className="material-symbols-outlined text-[17px]">forum</span>
                    <span className="hidden xl:inline">Reportar</span>
                </button>
                <button id="tema-oscuro" onClick={() => setOscuro((o) => !o)} title={oscuro ? 'Tema claro' : 'Tema oscuro'}
                        aria-pressed={oscuro}
                        className="relative grid place-items-center w-[30px] h-[30px] shrink-0 whitespace-nowrap rounded-full bg-white/12 ring-1 ring-white/25 hover:bg-white/20">
                    <span className="material-symbols-outlined text-[17px]">{oscuro ? 'light_mode' : 'dark_mode'}</span>
                </button>
                <button onClick={() => cambiarTour('bienvenida')} title="Volver a ver la bienvenida y el recorrido"
                        className="relative grid place-items-center w-[30px] h-[30px] shrink-0 whitespace-nowrap rounded-full bg-white/12 ring-1 ring-white/25 hover:bg-white/20">
                    <span className="material-symbols-outlined text-[17px]">help</span>
                </button>
                {/* Se cuenta solo: puentear un paso y olvidarse de sacar el cartel no puede
                    pasar, porque el cartel sale de la misma lista. */}
                {motorCaido ? (
                    <span title={motorCaido}
                          className="relative flex items-center gap-2 pl-2 pr-3 h-[30px] shrink-0 whitespace-nowrap rounded-full bg-rose-500/25 ring-1 ring-rose-200/40 text-[11.5px] font-bold">
                        <span className="w-2 h-2 rounded-full bg-rose-300" />
                        Motor caído
                    </span>
                ) : (
                    <span title={capacidades
                        ? `Motor en Python ${capacidades.python}. Operaciones: `
                          + Object.keys(capacidades.operaciones).join(', ')
                          + (PUENTEADOS.length < PASOS.length ? ' · el resto de los pasos todavía no está conectado (sin números)' : '')
                        : 'preguntando al Motor…'}
                          className="relative flex items-center gap-2 pl-2.5 pr-3 h-[30px] shrink-0 whitespace-nowrap rounded-full bg-white/12 ring-1 ring-white/25 text-[11.5px] font-bold"
                    >
                        <span className={`w-2 h-2 rounded-full ${capacidades ? (PUENTEADOS.length === PASOS.length ? 'bg-emerald-300 punto-vivo' : 'bg-amber-300') : 'bg-white/50'}`} />
                        {capacidades ? `Motor · ${PUENTEADOS.length}/${PASOS.length}` : 'buscando el Motor…'}
                    </span>
                )}
                {onCerrar && (
                    <button onClick={onCerrar} className="relative grid place-items-center w-8 h-8 rounded-lg hover:bg-white/15">
                        <span className="material-symbols-outlined text-xl">close</span>
                    </button>
                )}
            </header>

            {/* LOS PASOS. Columna vertebral del flujo: sin margen no hay recorte, sin recorte
                no hay ahuecado. Un tablero plano invita a apretar «exportar» primero. */}
            {/* centrado con márgenes automáticos y no con justify-center: en una ventana angosta (1100 px) el centrado
                cortaba los dos extremos sin poder llegar a ellos; así arranca a la izquierda y se desplaza */}
            <nav data-tour="pasos" className="entra relative z-20 pointer-events-none [&>*]:pointer-events-auto flex items-center gap-1.5 px-5 py-2.5 shrink-0 overflow-x-auto [scrollbar-width:thin] [&>:first-child]:ml-auto [&>:last-child]:mr-auto" style={{ animationDelay: '60ms' }}>
                <span data-tour="tipo" className="inline-flex items-center gap-1 mr-3 p-1 rounded-full bg-white/70 shadow-[var(--sombra-isla)]" role="group" aria-label="Qué se diseña">
                    {([['corona', 'Corona', 'dentistry'], ['carilla', 'Carilla', 'layers'], ['incrustacion', 'Incrustación', 'deployed_code'], ['onlay', 'Onlay', 'select_all'], ['perno', 'Perno muñón', 'vertical_align_bottom'], ['telescopica', 'Telescópica', 'stacks']] as const).map(([k, et, ic]) => (
                        <button key={k} id={`disenar-${k}`} aria-pressed={tipo === k} disabled={armando || !!puenteMedido}
                                title={({ corona: 'Corona: diente de biblioteca sobre el muñón', carilla: 'Carilla: copia el diente de antes de tallar (Pre-Op)',
                                    incrustacion: 'Incrustación (inlay): rellena la cavidad dentro de sus paredes; la cara de afuera es la pieza de biblioteca',
                                    onlay: 'Onlay: como la incrustación pero cubre cúspides', perno: 'Perno muñón: diente con conducto; el perno en el conducto y el muñón arriba, adentro del margen',
                                    telescopica: 'Telescópica: una corona primaria fija sobre el muñón y una secundaria que entra encima y lleva la prótesis removible' } as const)[k]
                                    + (EXPERIMENTAL[k] ? ` · EXPERIMENTAL: ${EXPERIMENTAL[k]}` : '')}
                                onClick={() => { if (k !== tipo) { setTipo(k); setSolido(null); setErrorSolido(null); } }}
                                className={`relative flex items-center gap-1 pl-2 pr-2.5 h-[30px] rounded-full text-[12px] font-bold whitespace-nowrap disabled:opacity-50 ${
                                    tipo === k ? 'btn-primario' : 'text-muted hover:text-body'}`}>
                            <span className="material-symbols-outlined text-[16px]">{ic}</span>{et}<Experimental id={k} corta />
                        </button>
                    ))}
                </span>
                {PASOS.map((p, i) => {
                    const bloq = noAplica.has(p.id) ? (tipo === 'perno' ? 'El perno muñón se arma desde el margen: no lleva corona de biblioteca ni ajuste de contactos.' : tipo === 'telescopica' ? 'La telescópica se arma desde el margen: la primaria y la secundaria no llevan corona de biblioteca ni ajuste de contactos.' : 'Una carilla copia el Pre-Op: no lleva corona de biblioteca ni ajuste de contactos.') : motivoBloqueo(p, listosEf);
                    const hecho = listos.has(p.id);
                    const actual = activo === p.id;
                    return (
                        <React.Fragment key={p.id}>
                            {i > 0 && <div className={`w-6 h-[2px] rounded-full ${hecho || listos.has(PASOS[i - 1].id) ? 'bg-gradient-to-r from-emerald-400 to-emerald-500' : 'bg-line'}`} />}
                            <button
                                onClick={() => !bloq && setActivo(p.id)}
                                disabled={!!bloq}
                                title={bloq ?? p.ayuda}
                                style={{ ['--tono' as string]: TONO[p.id] }}
                                className={`levita flex items-center gap-2 pl-1.5 pr-3.5 h-[36px] rounded-full text-[12.5px] font-bold ${
                                    actual ? 'btn-primario'
                                        : hecho ? 'bg-white text-body shadow-[var(--sombra-isla)] hover:shadow-[var(--sombra-flota)]'
                                            : bloq ? 'text-faint cursor-not-allowed'
                                                : 'bg-white/70 text-muted shadow-[var(--sombra-isla)] hover:text-body hover:bg-white'}`}
                            >
                                <span className={`grid place-items-center w-[28px] h-[28px] rounded-full ${
                                    actual ? 'bg-white/20 text-white' : hecho ? 'bg-emerald-500 text-white' : bloq ? 'bg-surface-muted text-faint' : 'chip-tono'}`}>
                                    <span className="material-symbols-outlined text-[17px]">{hecho && !actual ? 'check' : p.icono}</span>
                                </span>
                                {p.titulo}
                                {noAplica.has(p.id) && <span className="text-[10px] font-semibold opacity-80">no aplica</span>}
                                {!PUENTEADOS.includes(p.id) && (
                                    <span title="Este paso todavía no habla con el Motor: no muestra números ni se puede confirmar."
                                          className="material-symbols-outlined text-[14px] opacity-60">
                                        science
                                    </span>
                                )}
                            </button>
                        </React.Fragment>
                    );
                })}
            </nav>

            <div className="relative flex-1 min-h-0 flex gap-3 px-4 pb-4">
                {/* El riel de herramientas del lienzo, 42 px como en el planificador. */}
                <div data-tour="herramientas" className="entra relative z-10 isla self-start flex flex-col gap-1 p-1.5 shrink-0 !rounded-[18px]" style={{ animationDelay: '120ms' }}>
                    <button id="herr-medir" title="Medir: clic en dos puntos (distancia) o tres (y el ángulo en el del medio)"
                            onClick={() => { setMidiendo((m) => !m); setMedida([]); }}
                            className={`levita grid place-items-center w-[40px] h-[40px] rounded-xl ${midiendo ? 'btn-primario' : 'text-muted hover:text-body hover:bg-surface-muted'}`}>
                        <span className="material-symbols-outlined text-[20px]">straighten</span>
                    </button>
                    <button id="herr-corte" title="Corte: plano de frente a la vista o caja; sólo cambia la vista"
                            onClick={() => setCortando((c) => !c)}
                            className={`levita grid place-items-center w-[40px] h-[40px] rounded-xl ${cortando ? 'btn-primario' : 'text-muted hover:text-body hover:bg-surface-muted'}`}>
                        <span className="material-symbols-outlined text-[20px]">content_cut</span>
                    </button>
                    <button id="herr-editar" title="Editar la malla: seleccionar con un polígono o un pedazo suelto, y borrar, recortar, separar o cerrar agujeros"
                            disabled={!malla || (activo !== 'caso' && activo !== 'margen')}
                            onClick={() => setEditando((v) => !v)}
                            className={`levita grid place-items-center w-[40px] h-[40px] rounded-xl disabled:opacity-40 ${editando ? 'btn-primario' : 'text-muted hover:text-body hover:bg-surface-muted'}`}>
                        <span className="material-symbols-outlined text-[20px]">healing</span>
                    </button>
                    <div className="mx-2 my-0.5 h-px bg-line" />
                    {[['3d_rotation', 'Rotar'], ['pan_tool', 'Encuadrar'],
                      ['visibility', 'Mostrar y ocultar']].map(([ic, t]) => (
                        <button key={ic} title={`${t} — todavía sin implementar`}
                                className="grid place-items-center w-[40px] h-[40px] rounded-xl text-faint/70 cursor-not-allowed">
                            <span className="material-symbols-outlined text-[20px]">{ic}</span>
                        </button>
                    ))}
                </div>

                {tour === 'guia' && (
                    <GuiaPaso activo={activo} tono={TONO[activo]} progreso={progreso} onModo={cambiarTour}
                              onIrA={(p) => !motivoBloqueo(PASOS.find((x) => x.id === p)!, listosEf) && setActivo(p)} />
                )}

                {/* LA ZONA LIBRE. El dibujo 3D ocupa la ventana entera, detrás de todo (`pantallaCompleta`); esta caja es el
                    hueco entre los paneles, donde van los controles que flotan sobre el modelo, y la cámara centra la
                    imagen en ella. Sin `entra` ni nada con `transform`: el lienzo es `fixed` y un transform en un
                    ancestro lo encerraría en esta caja. */}
                <div ref={zonaLibre} data-tour="lienzo" className={`flex-1 min-w-0 relative z-0 overflow-hidden ${pasoPlegado ? '[&_#panel-capas]:top-[54px]' : ''}`}>
                    <LienzoCAD
                        pantallaCompleta
                        centroVista={centroVista}
                        vista={vistaLienzo}
                        ejeOclusal={corona?.oclusal ?? null}
                        materiales={verEnciaRosa && enciaRosaHecha?.archivo && activo === 'solido' ? { pieza: 'encia' } : undefined}
                        antagonista={antagonista && (activo === 'corona' || activo === 'oclusion' || activo === 'solido')
                            ? antagonistaVista[antagonista.ruta] ?? null : null}
                        poseAntagonista={activo === 'solido' ? poseAntagonista : null}
                        despiece={activo === 'modelo' && separarTroquel && troquel?.archivos && modelo?.arriba
                            ? modelo.arriba.vector.map((x) => x * SEPARACION_TROQUEL_MM) as [number, number, number] : null}
                        url={activo === 'modelo' && troquel?.archivos ? archivoDelMotor(troquel.archivos.alojamiento)
                            : activo === 'modelo' && modelo?.archivo ? archivoDelMotor(modelo.archivo) : malla ? archivoDelMotor(malla.archivo) : CORONA_DEMO}
                        pieza={verEnciaRosa && enciaRosaHecha?.archivo && activo === 'solido' ? archivoDelMotor(enciaRosaHecha.archivo) : activo === 'modelo' ? (troquel?.archivos ? archivoDelMotor(troquel.vista_troqueles ?? troquel.archivos.troquel) : null) : activo === 'solido' && tipo === 'perno' ? (perno?.archivo ? archivoDelMotor(perno.archivo) : null) : activo === 'solido' && tipo === 'telescopica' ? (tele ? archivoDelMotor(tele[verTele].archivo) : null) : activo === 'solido' && anclaje?.archivo ? archivoDelMotor(anclaje.archivo) : activo === 'solido' && solido?.archivo ? archivoDelMotor(solido.archivo)
                            : (activo === 'oclusion' || activo === 'solido') && oclusion?.archivo ? archivoDelMotor(oclusion.archivo)
                            : corona?.archivo && activo !== 'caso' && activo !== 'margen'
                            ? archivoDelMotor(corona.archivo) : null}
                        margen={activo === 'modelo' ? (contornoTroquel.length > 1 ? [...contornoTroquel, contornoTroquel[0]] : null) : margen?.puntos}
                        // Cuando el Motor rechazó un clic no devuelve anclajes: se muestran
                        // los clics crudos, que es lo único que hay, con el malo en rojo.
                        contornos={activo === 'modelo' && troquelesHechos.length ? troquelesHechos.map((h) => h.contorno) : null}
                        anclajes={activo === 'modelo' ? [...troquelesHechos.flatMap((h) => h.contorno), ...contornoTroquel]
                            : activo === 'corona' ? [contactosMano.mesial ?? corona?.contactos?.mesial?.punto,
                                contactosMano.distal ?? corona?.contactos?.distal?.punto].filter((p): p is number[] => !!p)
                            : margen?.anclajes?.length ? margen.anclajes : clics}
                        rechazado={margen?.clic_rechazado}
                        piezaViva={activo === 'solido' && !(verEnciaRosa && enciaRosaHecha?.archivo) ? vivo : piezaDelMapa ? mapa?.vivo ?? null : null}
                        otras={tipo === 'corona' && piezasArcada?.guardadas?.length
                            ? piezasArcada.guardadas.flatMap((g) => (g.ver ? [archivoDelMotor(g.ver)] : [])) : null}
                        onEsculpir={activo === 'solido' && vivo && modoEsculpir !== null && modoEsculpir !== 'mover' && modoEsculpir !== 'zonas' ? { tocar: tocarEsculpido, soltar: soltarEsculpido, rueda: ruedaEsculpido } : null}
                        onClic={midiendo ? (p) => setMedida((m) => (m.length >= 3 ? [p] : [...m, p]))
                            : editando && modoSeleccion === 'pedazo' ? (p) => setSeleccion({ punto: p })
                            : editando && modoSeleccion === 'puente' ? (p) => setPuentePts((b) => [...b, p])
                            : editando ? null
                            : activo === 'margen' && malla
                            ? (p) => { setErrorMargen(null); setClics((c) => [...c, p]); }
                            : activo === 'corona' && marcandoContacto
                            ? (p) => { setContactosMano((c) => ({ ...c, [marcandoContacto]: p })); setMarcandoContacto(null); }
                            : activo === 'modelo' && marcandoTroquel
                            ? (p) => setContornoTroquel((c) => [...c, p])
                            : activo === 'solido' && comoCorona && anclajeCfg.lado === 'punto' && modoEsculpir === null
                            ? (p) => { setAnclajePunto(p); setAnclaje(null); setErrorAnclaje(null); }
                            : null}
                        clicSoloEscaneo={!midiendo && activo === 'corona' && !!marcandoContacto}
                        medicion={midiendo ? medida : null}
                        poligono={editando && !midiendo && modoSeleccion === 'poligono'
                            ? { onCerrar: (sel) => setSeleccion(sel), onCancelar: () => setSeleccion(null) } : null}
                        clicEnElVacio={editando && modoSeleccion === 'puente' && puentePts.length ? puentePts[0] as [number, number, number] : null}
                        marcadas={editando ? (modoSeleccion === 'puente' ? (puentePts.length ? puentePts : null) : marcadas?.puntos ?? null) : null}
                        corte={cortando}
                    />
                    {midiendo && (
                        <div id="medida" className="absolute top-14 right-3 px-3 py-2 rounded-2xl vidrio text-[12px] tabular-nums">
                            {medida.length < 2 ? 'Medir: clic en la superficie (2 puntos = distancia, 3 = también el ángulo)'
                                : (() => {
                                    const d = (a: number[], b: number[]) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
                                    const [a, b, c] = medida;
                                    if (!c) return `${d(a, b).toFixed(2)} mm`;
                                    const u = a.map((x, i) => x - b[i]), v = c.map((x, i) => x - b[i]);
                                    const ang = (Math.acos(Math.max(-1, Math.min(1, (u[0] * v[0] + u[1] * v[1] + u[2] * v[2]) / (d(a, b) * d(c, b))))) * 180) / Math.PI;
                                    return `${d(a, b).toFixed(2)} mm · ${d(b, c).toFixed(2)} mm · ángulo ${ang.toFixed(1)}°`;
                                })()}
                        </div>
                    )}
                    {editando && malla && (
                        <div id="panel-editar" className={`absolute bottom-3 ${cortando ? 'left-[240px]' : 'left-3'} w-[290px] p-3 rounded-2xl vidrio text-[12px] flex flex-col gap-2.5`}>
                            <div className="flex items-center gap-2 font-bold text-body">
                                <span className="material-symbols-outlined text-[18px] text-acento">healing</span>Editar la malla
                            </div>
                            <div className="flex gap-1">
                                {([['poligono', 'Polígono', 'pentagon'], ['pedazo', 'Pedazo', 'scatter_plot'], ['puente', 'Puente', 'conversion_path']] as const).map(([k, t, ic]) => (
                                    <button key={k} id={`editar-${k}`} onClick={() => setModoSeleccion(k)}
                                            className={`flex-1 flex items-center justify-center gap-1 h-[30px] rounded-lg font-bold ${modoSeleccion === k ? 'btn-primario' : 'bg-surface text-muted'}`}>
                                        <span className="material-symbols-outlined text-[16px]">{ic}</span>{t}
                                    </button>
                                ))}
                            </div>
                            <p className="text-muted leading-snug">
                                {modoSeleccion === 'poligono'
                                    ? 'Clic para cada punto, doble clic para cerrar. Mover la vista lo borra: vale para la vista en que se dibujó.'
                                    : modoSeleccion === 'puente'
                                    ? 'El primer clic y el último sobre el mismo borde (una muesca del borde del escaneo, un agujero grande): se rellena el tramo más corto entre ellos y lo demás queda abierto. Los clics del medio, por el hueco, dibujan la curva del borde nuevo; sin ellos va recto.'
                                    : 'Clic sobre un pedazo suelto (una miga, un resto de mejilla): se marca entero.'}
                            </p>
                            {modoSeleccion === 'puente' && (
                                <div className="flex gap-1">
                                    <button id="editar-puente" disabled={editOcupado || puentePts.length < 2} onClick={() => editar('puente')}
                                            className="flex-1 h-[30px] rounded-lg btn-primario font-bold disabled:opacity-40">
                                        {puentePts.length >= 2
                                            ? (puentePts.length > 2 ? `Rellenar con la curva (${puentePts.length - 2} punto${puentePts.length > 3 ? 's' : ''})` : 'Rellenar entre los dos puntos')
                                            : `Falta${puentePts.length ? ' 1 clic' : 'n 2 clics'} en el borde`}
                                    </button>
                                    <button id="editar-puente-borrar" disabled={!puentePts.length} onClick={() => setPuentePts([])}
                                            className="h-[30px] px-2 rounded-lg bg-surface text-muted text-[11px] disabled:opacity-40">Empezar de nuevo</button>
                                </div>
                            )}
                            {modoSeleccion === 'poligono' && (
                                <label className="flex items-center gap-2 text-muted">
                                    <input id="editar-visible" type="checkbox" checked={soloVisible} onChange={(e) => setSoloVisible(e.target.checked)} />
                                    Sólo lo que se ve (no lo de atrás)
                                </label>
                            )}
                            <div id="editar-marcadas" className="font-semibold text-body tabular-nums">
                                {marcadas ? `${marcadas.caras.toLocaleString('es-AR')} triángulos marcados` : 'Nada marcado'}
                            </div>
                            <div className="grid grid-cols-3 gap-1">
                                {([['borrar', 'Borrar'], ['recortar', 'Quedarse'], ['separar', 'Separar']] as const).map(([k, t]) => (
                                    <button key={k} id={`editar-${k}`} disabled={!marcadas?.caras || editOcupado} onClick={() => editar(k)}
                                            title={k === 'borrar' ? 'Borra lo marcado' : k === 'recortar' ? 'Se queda con lo marcado y borra el resto' : 'Saca lo marcado a otra malla'}
                                            className="h-[30px] rounded-lg bg-surface text-body font-bold disabled:opacity-40">{t}</button>
                                ))}
                            </div>
                            <div className="flex items-center gap-1">
                                <button id="editar-cerrar" disabled={editOcupado || (!marcadas?.caras && !(Number(diametroAgujero.replace(',', '.')) > 0))}
                                        onClick={() => editar('cerrar_agujeros')}
                                        title="Con algo marcado: cierra los agujeros de esa zona. Sin selección: los de hasta el diámetro. El borde del escaneo nunca."
                                        className="flex-1 h-[30px] rounded-lg bg-surface text-body font-bold disabled:opacity-40">Cerrar agujeros</button>
                                {!marcadas?.caras && (
                                    <label className="flex items-center gap-1 text-muted">hasta
                                        <input id="editar-diametro" value={diametroAgujero} onChange={(e) => setDiametroAgujero(e.target.value)}
                                               placeholder="—" inputMode="decimal" className="w-[46px] h-[30px] px-1.5 rounded-lg bg-surface border border-line text-body text-right" />mm
                                    </label>
                                )}
                            </div>
                            <div className="flex items-center gap-1">
                                <button id="editar-alisar" disabled={editOcupado || !marcadas?.caras || !(Number(pasadas) >= 1 && Number(pasadas) <= 100)}
                                        onClick={() => editar('alisar')}
                                        title="Alisa lo marcado (Taubin: no hunde la zona). El contorno de la selección queda quieto y empalma con lo de alrededor"
                                        className="flex-1 h-[30px] rounded-lg bg-surface text-body font-bold disabled:opacity-40">Alisar</button>
                                <label className="flex items-center gap-1 text-muted">pasadas
                                    <input id="editar-pasadas" value={pasadas} onChange={(e) => setPasadas(e.target.value.replace(/\D/g, ''))}
                                           placeholder="1–100" inputMode="numeric" className="w-[54px] h-[30px] px-1.5 rounded-lg bg-surface border border-line text-body text-right" />
                                </label>
                            </div>
                            <div className="flex items-center gap-1">
                                <button id="editar-sueltos" disabled={editOcupado || !(Number(maxPedazo) >= 1)} onClick={() => editar('quitar_pedazos')}
                                        title={`Borra los pedazos sueltos más chicos que eso (la arcada, el mayor, nunca). Hoy: ${malla.pedazos} pedazo(s)`}
                                        className="flex-1 h-[30px] rounded-lg bg-surface text-body font-bold disabled:opacity-40">Quitar sueltos</button>
                                <label className="flex items-center gap-1 text-muted">de menos de
                                    <input id="editar-max-pedazo" value={maxPedazo} onChange={(e) => setMaxPedazo(e.target.value.replace(/\D/g, ''))}
                                           placeholder="—" inputMode="numeric" className="w-[54px] h-[30px] px-1.5 rounded-lg bg-surface border border-line text-body text-right" />
                                </label>
                            </div>
                            <div className="flex items-center gap-2">
                                <button id="editar-deshacer" disabled={!edicion?.deshacer || editOcupado} onClick={() => editar('deshacer')}
                                        className="flex items-center gap-1 h-[28px] px-2.5 rounded-lg bg-surface text-body font-bold disabled:opacity-40">
                                    <span className="material-symbols-outlined text-[16px]">undo</span>Deshacer{edicion?.deshacer ? ` (${edicion.deshacer})` : ''}
                                </button>
                                {seleccion && <button onClick={() => setSeleccion(null)} className="text-muted hover:text-body">Limpiar selección</button>}
                            </div>
                            {edicion && <p id="editar-resultado" className={`leading-snug ${edicion.error ? 'text-riesgo' : 'text-ok'}`}>{edicion.texto}</p>}
                        </div>
                    )}
                    {/* Abajo a la derecha y no arriba a la izquierda: el paso «Caso» ocupa
                        esa esquina con la lista de archivos y le cortaba la mitad al cartel. */}
                    <div title={malla ? `La vista está a ${(malla.vista_error_max_mm * 1000).toFixed(0)} µm de la malla de trabajo (${malla.fuente_vista})` : undefined}
                         className="absolute bottom-[42px] right-3 flex items-center gap-1.5 px-2 h-[24px] rounded-md vidrio text-[10.5px] font-semibold text-muted tabular-nums">
                        <span className="material-symbols-outlined text-[14px] text-acento">dentistry</span>
                        {malla
                            ? `${malla.triangulos.toLocaleString('es-AR')} triángulos · vista a ${(malla.vista_error_max_mm * 1000).toFixed(0)} µm`
                            : 'Corona 16 · biblioteca propia (ejemplo)'}
                    </div>
                    {/* LOS ANCLAJES. Van sobre el lienzo y no en el riel de la izquierda:
                        se usan mirando la pieza, y llevar la vista de un lado al otro para
                        deshacer un clic es lo que hace que uno deje de corregirlos. */}
                    {activo === 'margen' && malla && (
                        <div className="absolute top-3 left-3 flex items-center gap-1.5 px-2 h-[34px] rounded-lg bg-app/85 backdrop-blur border border-line">
                            <span className="material-symbols-outlined text-[16px] text-aviso">
                                where_to_vote
                            </span>
                            <span className="text-[11.5px] font-bold tabular-nums pr-1">
                                {clics.length} {clics.length === 1 ? 'anclaje' : 'anclajes'}
                            </span>
                            {trazando && (
                                <span className="text-[11px] text-muted pr-1">calculando…</span>
                            )}
                            {/* EL MÉTODO DE LA CURVA: Apex (el de producción, medido mejor) o la geodésica (para comparar). */}
                            <span className="inline-flex rounded-md border border-line overflow-hidden" role="group" aria-label="Método del margen">
                                {(['apex', 'geodesica'] as const).map((k) => (
                                    <button key={k} onClick={() => setMetodo(k)} aria-pressed={metodo === k}
                                            title={k === 'apex' ? 'Spline de Apex sobre la superficie (menos de la mitad de error en el banco)' : 'Geodésica entre anclajes (la de antes, para comparar)'}
                                            className={`px-1.5 h-[24px] text-[11px] font-bold ${metodo === k ? 'btn-primario' : 'text-muted hover:text-body'}`}>
                                        {k === 'apex' ? 'Apex' : 'Geodésica'}
                                    </button>
                                ))}
                            </span>
                            <button
                                onClick={() => { setErrorMargen(null); setClics((c) => c.slice(0, -1)); }}
                                disabled={!clics.length}
                                title="Deshacer el último anclaje"
                                className="grid place-items-center w-[26px] h-[26px] rounded-md text-muted hover:text-body disabled:text-faint"
                            >
                                <span className="material-symbols-outlined text-[17px]">undo</span>
                            </button>
                            <button
                                onClick={() => { setErrorMargen(null); setClics([]); }}
                                disabled={!clics.length}
                                title="Vaciar y empezar el margen de nuevo"
                                className="grid place-items-center w-[26px] h-[26px] rounded-md text-muted hover:text-body disabled:text-faint"
                            >
                                <span className="material-symbols-outlined text-[17px]">delete_sweep</span>
                            </button>
                        </div>
                    )}

                    {/* LOS CONTROLES DE LA CORONA. Los dos datos que el margen NO puede dar:
                        qué pieza es, y hacia dónde mira. Van sobre el lienzo porque se
                        eligen MIRANDO el resultado. */}
                    {tipo === 'corona' && malla && (corona?.archivo || hechas.size > 0)
                      && (activo === 'margen' || activo === 'corona' || activo === 'oclusion' || activo === 'solido') && (
                        <PiezasDeLaArcada r={piezasArcada} activa={corona?.archivo ? corona.fdi ?? fdi : null}
                                          puedeOtra={!!corona?.archivo && !colocando && !ajustando} ocupado={cambiandoPieza}
                                          error={errorPiezas} onOtra={() => void otraPieza()} onAbrir={(f) => void abrirPieza(f)}
                                          onBorrar={(f) => void borrarPieza(f)} />
                    )}
                    {piezaDelMapa && malla && (
                        <LeyendaMapa prendido={verMapa} onCambiar={() => setVerMapa((v) => !v)} r={mapa?.r ?? null}
                                     cargando={midiendoMapa} error={errorMapa} />
                    )}
                    {activo === 'corona' && malla && (
                        <OpcionesCorona
                            biblioteca={biblioteca} fdi={fdi} onFdi={setFdi} hechas={hechas} forma={forma} onForma={setForma}
                            cuspides={cuspides} onCuspides={setCuspides} giro={giro} onGiro={setGiro}
                            corona={corona} colocando={colocando}
                            contactos={{
                                mesial: contactosMano.mesial ? 'clic' : corona?.contactos?.mesial?.origen ?? null,
                                distal: contactosMano.distal ? 'clic' : corona?.contactos?.distal?.origen ?? null,
                            }}
                            marcandoContacto={marcandoContacto}
                            onMarcarContacto={(k) => setMarcandoContacto((m) => (m === k ? null : k))}
                            hayContactosMano={!!(contactosMano.mesial || contactosMano.distal)}
                            onBorrarContactos={() => setContactosMano({})}
                        />
                    )}

                    {/* De qué arcada sale la dirección oclusal. No es un detalle: con la
                        equivocada la corona queda al revés y se ve como un diente normal. */}
                    {/* LAS DISTANCIAS DE LA OCLUSIÓN. Con su fuente (regla del CAD): sin fuente, el Motor se niega. */}
                    {((activo === 'oclusion' && corona?.stl) || ((activo === 'modelo' || activo === 'enviar') && malla)
                      || (activo === 'solido' && (corona?.stl || margen?.aprueba))) && (
                        <button id="panel-plegar" onClick={() => setPanelPlegado((v) => !v)}
                                title={panelPlegado ? 'Mostrar el panel de cotas' : 'Plegar el panel para ver el modelo'}
                                aria-label={panelPlegado ? 'Mostrar el panel de cotas' : 'Plegar el panel'}
                                className={`absolute top-3 z-10 h-8 rounded-lg vidrio inline-flex items-center gap-1 px-2 text-[11px] font-semibold ${panelPlegado ? 'left-3' : 'left-[316px]'}`}>
                            <span className="material-symbols-outlined text-[16px]">{panelPlegado ? 'left_panel_open' : 'left_panel_close'}</span>
                            {panelPlegado && 'Panel'}
                        </button>
                    )}
                    {activo === 'oclusion' && corona?.stl && (
                        <div className={`absolute top-3 left-3 w-[300px] max-h-[calc(100%-1.5rem)] overflow-y-auto p-3 rounded-2xl vidrio space-y-2 text-[12px] ${panelPlegado ? 'hidden' : ''}`}>
                            <div className="font-bold flex items-center gap-1.5"><span className="material-symbols-outlined text-[16px] text-acento">compare_arrows</span>Distancias buscadas</div>
                            {([['antagonista_um', 'Al antagonista', -100, 200, false], ['vecino_um', 'A cada vecino', -100, 150, false],
                               ['entrada_um', 'Entrada al vecino antes de recortar', 0, 300, true]] as const).map(([k, et, min, max, pos]) => (
                                <DistanciaConEscala key={k} id={`ocl-${k}`} etiqueta={et} valor={distancias[k]} min={min} max={max} soloPositiva={pos}
                                                    onCambio={(v) => setDistancias((d) => ({ ...d, [k]: v }))} />
                            ))}
                            <label className="block">
                                <span className="text-muted">Fuente (protocolo del laboratorio, pedido del profesional)</span>
                                <input id="ocl-fuente" value={distancias.fuente} onChange={(e) => setDistancias((d) => ({ ...d, fuente: e.target.value }))}
                                       placeholder="p. ej. protocolo del laboratorio, versión"
                                       className="mt-1 w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                            </label>
                            <label className="flex items-center gap-2" title="La corona se ajusta contra el antagonista en cada paso de la protrusión y las lateralidades (guiadas por los dientes del paciente), no sólo en céntrica. Usa los valores del «Articulador virtual» (paso Sólido)">
                                <input id="ocl-movimientos" type="checkbox" checked={conMovimientos} onChange={(e) => setConMovimientos(e.target.checked)} />
                                <span>También contra los movimientos del articulador</span>
                            </label>
                            <label className="block" title="En un pilar de puente, el lado del póntico: del otro lado del hueco hay reborde u otro pilar, y tirar la corona hacia ahí la deforma">
                                <span className="text-muted">Lado del póntico (sin vecino)</span>
                                <select id="ocl-sin-vecino" value={sinVecino} onChange={(e) => setSinVecino(e.target.value as '' | 'mesial' | 'distal')}
                                        className="mt-1 w-full h-7 rounded-md bg-surface border border-line px-1">
                                    <option value="">ninguno (corona sola)</option>
                                    <option value="mesial">mesial</option>
                                    <option value="distal">distal</option>
                                </select>
                            </label>
                            <label className="block" title="Sólo cuenta si en la arcada de enfrente ya hay una corona nueva ajustada: el Motor la suma al antagonista">
                                <span className="text-muted">Con una corona nueva enfrente, se recorta</span>
                                <select id="ocl-enfrentadas" value={modoEnfrentadas} onChange={(e) => setModoEnfrentadas(e.target.value as 'esta' | 'mitad' | 'la otra')}
                                        className="mt-1 w-full h-7 rounded-md bg-surface border border-line px-1">
                                    <option value="esta">esta (la de enfrente queda fija)</option>
                                    <option value="mitad">la mitad cada una</option>
                                    <option value="la otra">la de enfrente (esta no se toca contra ella)</option>
                                </select>
                            </label>
                            {conMovimientos && (
                                <div className="space-y-1">
                                    <div className="text-muted text-[11px]">{registro
                                        ? `Con el movimiento registrado del paciente (${registro.nombre}): reemplaza al articulador.`
                                        : 'Toma el montaje y los cóndilos del panel «Articulador virtual» (en «Sólido»); si faltan, el Motor dice cuál.'}</div>
                                    <div className="flex gap-1.5 items-center">
                                        <label className="flex-1 h-7 rounded-md border border-line grid place-items-center cursor-pointer"
                                               title="El movimiento de la mandíbula que grabó un registrador, ya vinculado a los escaneos: CSV (tiempo y la matriz en filas, 12 o 16 números) o JSON">
                                            {registro ? 'Cambiar el registro' : 'Movimiento registrado…'}
                                            <input id="ocl-registro" type="file" accept=".csv,.txt,.json" className="hidden"
                                                   onChange={async (e) => { const f = e.target.files?.[0]; if (f) setRegistro({ nombre: f.name, texto: await f.text() }); e.target.value = ''; }} />
                                        </label>
                                        {registro && <button onClick={() => setRegistro(null)} className="h-7 px-2 rounded-md border border-line">Quitar</button>}
                                    </div>
                                </div>
                            )}
                            <button onClick={() => void ajustarOclusion()} disabled={ajustando}
                                    className="w-full h-8 rounded-md btn-primario font-bold disabled:opacity-50">
                                {ajustando ? 'Ajustando…' : 'Ajustar contactos'}
                            </button>
                        </div>
                    )}

                    {/* LA BASE DEL MODELO. Las medidas dependen de la impresora y del laboratorio: con su fuente, o el Motor se niega. */}
                    {activo === 'modelo' && malla && (
                        <div id="panel-modelo" className={`absolute top-3 left-3 w-[300px] max-h-[calc(100%-1.5rem)] overflow-y-auto p-3 rounded-2xl vidrio space-y-2 text-[12px] ${panelPlegado ? 'hidden' : ''}`}>
                            <div className="font-bold flex items-center gap-1.5"><span className="material-symbols-outlined text-[16px] text-acento">view_in_ar</span>Base del modelo</div>
                            {([['altura_total_mm', 'Altura total (mm)', 1], ['altura_minima_base_mm', 'Base mínima (mm)', 0.5]] as const).map(([k, et, paso]) => (
                                <label key={k} className="flex items-center justify-between gap-2">
                                    <span className="text-muted">{et}</span>
                                    <input id={`mod-${k}`} type="number" step={paso} min={0} value={baseModelo[k]}
                                           onChange={(e) => setBaseModelo((b) => ({ ...b, [k]: Number(e.target.value) }))}
                                           className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                </label>
                            ))}
                            <label className="flex items-center gap-2">
                                <input id="mod-hueco" type="checkbox" checked={baseModelo.hueco} onChange={(e) => setBaseModelo((b) => ({ ...b, hueco: e.target.checked }))} />
                                <span>Hueco, con un drenaje por bolsa</span>
                            </label>
                            <label className="flex items-center gap-2" title="Superficie que el escáner no midió: se informa agujero por agujero y el troquel no se corta encima">
                                <input id="mod-tapar_grandes" type="checkbox" checked={baseModelo.tapar_grandes} onChange={(e) => setBaseModelo((b) => ({ ...b, tapar_grandes: e.target.checked }))} />
                                <span>Tapar también los agujeros grandes</span>
                            </label>
                            {baseModelo.hueco && ([['espesor_pared_mm', 'Pared (mm)'], ['drenaje_mm', 'Diámetro del drenaje (mm)']] as const).map(([k, et]) => (
                                <label key={k} className="flex items-center justify-between gap-2">
                                    <span className="text-muted">{et}</span>
                                    <input id={`mod-${k}`} type="number" step={0.5} min={0} value={baseModelo[k]}
                                           onChange={(e) => setBaseModelo((b) => ({ ...b, [k]: Number(e.target.value) }))}
                                           className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                </label>
                            ))}
                            <label className="block">
                                <span className="text-muted">Fuente (impresora, protocolo del laboratorio)</span>
                                <input id="mod-fuente" value={baseModelo.fuente} onChange={(e) => setBaseModelo((b) => ({ ...b, fuente: e.target.value }))}
                                       placeholder="p. ej. guía de la impresora, versión"
                                       className="mt-1 w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                            </label>
                            <button id="mod-armar" onClick={() => void armarModelo()} disabled={armandoModelo}
                                    className="w-full h-8 rounded-md btn-primario font-bold disabled:opacity-50">
                                {armandoModelo ? 'Armando…' : 'Armar modelo'}
                            </button>
                            {modelo?.aprueba && (
                                <div id="panel-troquel" className="pt-2 mt-1 border-t border-line space-y-2">
                                    <div className="font-bold">Troquel</div>
                                    <div className="flex items-center gap-1.5">
                                        <button id="tq-marcar" onClick={() => setMarcandoTroquel((x) => !x)}
                                                className={`flex-1 h-7 rounded-md text-[11px] ${marcandoTroquel ? 'btn-primario' : 'bg-surface text-body'}`}>
                                            {marcandoTroquel ? 'Marcando: clic alrededor del pilar' : 'Marcar el contorno'}
                                        </button>
                                        <span className="tabular-nums text-muted">{contornoTroquel.length}</span>
                                        <button id="tq-borrar" onClick={() => { setContornoTroquel([]); setTroquelesHechos([]); setTroquel(null); }} className="h-7 px-2 rounded-md bg-surface text-muted text-[11px]">Borrar</button>
                                    </div>
                                    <div className="flex items-center gap-1.5" title="Con varios troqueles cada uno lleva el número de su pieza: así se llama el archivo y el laboratorio sabe dónde va">
                                        <span className="text-muted">Pieza</span>
                                        <input id="tq-fdi" type="number" min={11} max={48} value={fdiTroquel || fdi}
                                               onChange={(e) => setFdiTroquel(Number(e.target.value))}
                                               className="w-14 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                        <button id="tq-otro" disabled={contornoTroquel.length < 3}
                                                onClick={() => { setTroquelesHechos((h) => [...h, { contorno: contornoTroquel, fdi: fdiTroquel || fdi }]); setContornoTroquel([]); setFdiTroquel(0); setTroquel(null); }}
                                                className="flex-1 h-7 rounded-md bg-surface text-body text-[11px] disabled:opacity-40">Marcar otro troquel</button>
                                    </div>
                                    {troquelesHechos.length > 0 && (
                                        <div className="text-[11px] text-muted">Ya marcados: {troquelesHechos.map((h) => h.fdi).join(', ')}. El que se está marcando es el {fdiTroquel || fdi}.</div>
                                    )}
                                    {([['holgura_mm', 'Holgura (mm)', 0.05], ['dejar_base_mm', 'Base debajo (mm, 0 = pasante)', 0.5]] as const).map(([k, et, paso]) => (
                                        <label key={k} className="flex items-center justify-between gap-2">
                                            <span className="text-muted">{et}</span>
                                            <input id={`tq-${k}`} type="number" step={paso} min={0} value={cotasTroquel[k]}
                                                   onChange={(e) => setCotasTroquel((c) => ({ ...c, [k]: Number(e.target.value) }))}
                                                   className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                        </label>
                                    ))}
                                    <details id="tq-mas" className="space-y-1.5">
                                        <summary className="cursor-pointer text-muted">Eje cónico, holgura por profundidad, zanja, repisa y fricción</summary>
                                        {([['conicidad_grados', 'Conicidad (° por lado)', 0.5], ['conicidad_alto_mm', 'Alto de la conicidad (mm, 0 = todo)', 0.5],
                                           ['dinamica_mm', 'Holgura extra abajo (mm)', 0.01], ['dinamica_desde_mm', '…desde (mm bajo el cuello)', 0.5],
                                           ['dinamica_hasta_mm', '…hasta (mm bajo el cuello)', 0.5], ['zanja_ancho_mm', 'Zanja: ancho (mm, 0 = sin)', 0.1],
                                           ['zanja_profundidad_mm', 'Zanja: profundidad (mm)', 0.1], ['repisa_ancho_mm', 'Repisa: ancho (mm, 0 = sin)', 0.1],
                                           ['repisa_bajo_cuello_mm', 'Repisa: mm bajo el cuello', 0.5],
                                           ['friccion_barras', 'Barras de fricción (0 = sin)', 1], ['friccion_ancho_mm', '…ancho de cada una (mm)', 0.1],
                                           ['friccion_holgura_mm', '…hueco en la barra (mm, 0 = toca)', 0.05], ['friccion_desde_mm', '…desde (mm bajo el cuello)', 0.5],
                                           ['friccion_hasta_mm', '…hasta (mm bajo el cuello)', 0.5],
                                           ...(cotasTroquel.dejar_base_mm > 0 ? [['holgura_vertical_mm', 'Holgura bajo el piso (mm, 0 = la misma)', 0.05] as const] : [])] as const).map(([k, et, paso]) => (
                                            <label key={k} className="flex items-center justify-between gap-2">
                                                <span className="text-muted">{et}</span>
                                                <input id={`tq-${k}`} type="number" step={paso} min={0} value={cotasTroquel[k]}
                                                       onChange={(e) => setCotasTroquel((c) => ({ ...c, [k]: Number(e.target.value) }))}
                                                       className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                            </label>
                                        ))}
                                        <div className="text-[11px] text-faint">El cuello es lo más bajo de la encía sobre el contorno: por encima no se toca. La zanja va por fuera del margen marcado en «Margen». La repisa es el escalón donde asienta: apoya lo que pasa de la holgura. Las barras de fricción son franjas del alojamiento que se acercan al troquel: lo sujetan sin que roce todo el largo. Todo con la misma fuente que la holgura.</div>
                                    </details>
                                    <input id="tq-fuente" value={cotasTroquel.fuente} onChange={(e) => setCotasTroquel((c) => ({ ...c, fuente: e.target.value }))}
                                           placeholder="fuente de la holgura (impresora)" className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                    {cotasTroquel.dejar_base_mm > 0 && (<>
                                        {([['pin_diametro_mm', 'Pin Ø (mm)'], ['pin_holgura_mm', 'Holgura del pin (mm)'], ['ranuras', 'Ranuras por pin (0 = sin)'],
                                           ...(cotasTroquel.ranuras > 0 ? [['ranura_profundidad_mm', 'Ranura: profundidad (mm)'] as const, ['ranura_alto_mm', 'Ranura: alto (mm)'] as const] : [])] as const).map(([k, et]) => (
                                            <label key={k} className="flex items-center justify-between gap-2">
                                                <span className="text-muted">{et}</span>
                                                <input id={`tq-${k}`} type="number" step={0.05} min={0} value={cotasTroquel[k]}
                                                       onChange={(e) => setCotasTroquel((c) => ({ ...c, [k]: Number(e.target.value) }))}
                                                       className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                            </label>
                                        ))}
                                        <input id="tq-pin_fuente" value={cotasTroquel.pin_fuente} onChange={(e) => setCotasTroquel((c) => ({ ...c, pin_fuente: e.target.value }))}
                                               placeholder="fuente del pin" className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                    </>)}
                                    <button id="tq-cortar" onClick={() => void cortarTroquel()} disabled={cortandoTroquel || contornoTroquel.length < 3}
                                            className="w-full h-8 rounded-md btn-primario font-bold disabled:opacity-50">
                                        {cortandoTroquel ? 'Cortando…' : 'Cortar troquel'}
                                    </button>
                                    {troquel?.archivos && modelo?.arriba && (
                                        <button id="tq-separar" onClick={() => setSepararTroquel((v) => !v)}
                                                className={`w-full h-7 rounded-md border border-line font-semibold ${separarTroquel ? 'btn-primario' : 'bg-surface'}`}>
                                            {separarTroquel ? 'Volver a ponerlo en su lugar' : `Sacar el troquel (${SEPARACION_TROQUEL_MM} mm hacia arriba, sólo la vista)`}
                                        </button>
                                    )}
                                </div>
                            )}
                        </div>
                    )}

                    {/* EL PEDIDO. El material se elige de la lista del Motor: un material tipeado o adivinado se fabrica igual. */}
                    {activo === 'enviar' && malla && (
                        <div id="panel-enviar" className={`absolute top-3 left-3 w-[300px] max-h-[calc(100%-1.5rem)] overflow-y-auto p-3 rounded-2xl vidrio space-y-2 text-[12px] ${panelPlegado ? 'hidden' : ''}`}>
                            <div className="font-bold flex items-center gap-1.5"><span className="material-symbols-outlined text-[16px] text-acento">outbox</span>Pedido al laboratorio · {puenteMedido && tramo ? `puente ${tramo.orden.flatMap((p, k) => [p, ...(tramo.tramos[k] ?? [])]).join('-')}` : `pieza ${fdi}`}</div>
                            <label className="flex items-center justify-between gap-2">
                                <span className="text-muted">Material</span>
                                <select id="env-material" value={pedidoLab.material} onChange={(e) => setPedidoLab((p) => ({ ...p, material: e.target.value }))}
                                        className="w-40 h-7 rounded-md bg-surface border border-line px-1.5">
                                    <option value="">elegir…</option>
                                    {(capacidades?.materiales_laboratorio ?? []).map((m) => <option key={m} value={m}>{m}</option>)}
                                </select>
                            </label>
                            {([['detalle_material', 'Marca y lote'], ['color', 'Color']] as const).map(([k, et]) => (
                                <label key={k} className="flex items-center justify-between gap-2">
                                    <span className="text-muted">{et}</span>
                                    <input id={`env-${k}`} value={pedidoLab[k]} onChange={(e) => setPedidoLab((p) => ({ ...p, [k]: e.target.value }))}
                                           className="w-40 h-7 rounded-md bg-surface border border-line px-1.5" />
                                </label>
                            ))}
                            <button id="env-armar" onClick={() => void armarEnvio()} disabled={enviando}
                                    className="w-full h-8 rounded-md btn-primario font-bold disabled:opacity-50">
                                {enviando ? 'Armando…' : 'Armar el caso'}
                            </button>
                            {EN_ESCRITORIO && envio?.aprueba && envio.destino && (
                                <button onClick={() => void mostrarCarpeta(envio.destino!)}
                                        className="w-full h-8 rounded-md border border-line font-bold hover:bg-surface-muted">
                                    Abrir la carpeta del caso
                                </button>
                            )}
                            {envio?.pedido && <pre id="env-pedido" className="max-h-48 overflow-auto whitespace-pre-wrap text-[10.5px] text-muted bg-surface/60 rounded-md p-2">{envio.pedido}</pre>}
                        </div>
                    )}

                    {activo === 'solido' && tipo === 'perno' && (
                        <div id="perno" className={`absolute top-3 left-3 w-[300px] max-h-[calc(100%-1.5rem)] overflow-y-auto p-3 rounded-2xl vidrio space-y-1.5 text-[12px] ${panelPlegado ? 'hidden' : ''}`}>
                            <div className="font-bold flex items-center gap-1.5"><span className="material-symbols-outlined text-[16px] text-acento">vertical_align_bottom</span>Perno muñón</div>
                            {(
                                <>
                                    <div className="text-[11px] text-muted">Una sola pieza: el perno llena el conducto desobturado (menos el cemento) y el muñón arma arriba la preparación de la corona, adentro del margen. El escaneo tiene que mostrar el conducto (escaneado del modelo o de la impresión).</div>
                                    {([['cemento', 'Cemento del perno y el muñón (mm)', 0.01], ['alto', 'Alto del muñón desde el margen (mm)', 0.5], ['conv', 'Convergencia total del muñón (°)', 1], ['retiro', 'Retiro del muñón desde el margen (mm)', 0.1]] as const).map(([k, et, paso]) => (
                                        <label key={k} className="flex items-center justify-between gap-2">
                                            <span className="text-muted">{et}</span>
                                            <input id={`perno-${k}`} type="number" step={paso} value={pernoCfg[k]}
                                           onChange={(e) => { setPernoCfg((p) => ({ ...p, [k]: Number(e.target.value) })); setPerno(null); }}
                                           className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                        </label>
                                    ))}
                                    <input id="perno-fuente-cemento" value={pernoCfg.fuenteCem} placeholder="Fuente del cemento (IFU del cemento, protocolo)"
                                           onChange={(e) => setPernoCfg((p) => ({ ...p, fuenteCem: e.target.value }))}
                                           className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                    <input id="perno-fuente-munon" value={pernoCfg.fuenteMun} placeholder="Fuente del muñón (alto, convergencia, retiro)"
                                           onChange={(e) => setPernoCfg((p) => ({ ...p, fuenteMun: e.target.value }))}
                                           className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                    <div className="font-semibold pt-1">Criterios que se controlan</div>
                                    {([['ferula', 'Férula mínima (mm)', 0.1], ['sellado', 'Sellado apical mínimo (mm)', 0.5]] as const).map(([k, et, paso]) => (
                                        <label key={k} className="flex items-center justify-between gap-2">
                                            <span className="text-muted">{et}</span>
                                            <input id={`perno-${k}`} type="number" step={paso} value={pernoCfg[k]}
                                           onChange={(e) => { setPernoCfg((p) => ({ ...p, [k]: Number(e.target.value) })); setPerno(null); }}
                                           className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                        </label>
                                    ))}
                                    <input id="perno-fuente-criterios" value={pernoCfg.fuenteCrit} placeholder="Fuente de los criterios (literatura)"
                                           onChange={(e) => setPernoCfg((p) => ({ ...p, fuenteCrit: e.target.value }))}
                                           className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                    <label className="flex items-center justify-between gap-2">
                                        <span className="text-muted">Largo de la raíz, del margen al ápice (radiografía, mm)</span>
                                        <input id="perno-raiz" type="number" step={0.5} value={pernoCfg.raiz} placeholder="—"
                                               onChange={(e) => { setPernoCfg((p) => ({ ...p, raiz: e.target.value })); setPerno(null); }}
                                               className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                    </label>
                                    <button id="perno-armar" onClick={armarPerno} disabled={armandoPerno}
                                            className="w-full h-8 rounded-lg btn-primario font-bold text-[12px] disabled:opacity-50">
                                        {armandoPerno ? 'Armando el perno muñón…' : 'Armar perno muñón'}
                                    </button>
                                    {errorPerno && <div className="text-[11px] text-riesgo">{errorPerno}</div>}
                                    {perno && (
                                        <div id="perno-medido" className="text-[11px] space-y-0.5">
                                            <div>Perno: <b>{perno.medidas.largo_perno_mm.toFixed(1)} mm</b> desde el margen{perno.medidas.diametro_entrada_mm != null && <>, Ø {perno.medidas.diametro_entrada_mm.toFixed(2)} mm a la entrada</>}{perno.medidas.diametro_fondo_mm != null && <> y {perno.medidas.diametro_fondo_mm.toFixed(2)} al fondo</>}</div>
                                            <div>Muñón: <b>{perno.medidas.alto_munon_mm.toFixed(1)} mm</b> de alto{perno.medidas.convergencia_grados != null && <>, {perno.medidas.convergencia_grados.toFixed(0)}° de convergencia</>} · cemento real {(1000 * perno.medidas.cemento_minimo_mm).toFixed(0)} µm</div>
                                            <div>Férula: <b>{perno.medidas.ferula_min_mm.toFixed(1)} mm</b> en el sector más bajo (mediana {perno.medidas.ferula_mediana_mm.toFixed(1)})</div>
                                            {perno.medidas.sellado_apical_mm != null && <div>Sellado apical que queda: <b>{perno.medidas.sellado_apical_mm.toFixed(1)} mm</b></div>}
                                            <div className={perno.aprueba ? 'text-ok font-semibold' : 'text-riesgo font-semibold'}>{perno.aprueba ? 'Aprueba' : 'No aprueba'}{perno.medidas.cerrada ? '' : ' · la pieza no cerró'}</div>
                                            {perno.avisos.map((x) => <div key={x} className="text-riesgo">{x}</div>)}
                                            <a id="perno-stl" href={archivoDelMotor(perno.stl)} download className="text-acento font-semibold">Bajar el perno muñón (STL)</a>
                                        </div>
                                    )}
                                </>
                            )}
                        </div>
                    )}
                    {/* EL MATERIAL DEL SÓLIDO. Cada cota con su fuente (regla del CAD): sin fuente, la cáscara se niega. */}
                    {activo === 'solido' && tipo === 'telescopica' && (
                        <div id="telescopica" className={`absolute top-3 left-3 w-[300px] max-h-[calc(100%-1.5rem)] overflow-y-auto p-3 rounded-2xl vidrio space-y-1.5 text-[12px] ${panelPlegado ? 'hidden' : ''}`}>
                            <div className="font-bold flex items-center gap-1.5"><span className="material-symbols-outlined text-[16px] text-acento">stacks</span>Corona telescópica</div>
                            <div className="text-[11px] text-muted">La primaria se cementa en el muñón: abajo un collar que sigue el diente y arriba una pared fresada que converge apenas. La secundaria entra encima por fricción y va dentro de la prótesis removible.</div>
                            <div className="font-semibold pt-1">Primaria</div>
                            {([['cemento', 'Cemento (mm)', 0.01], ['alto', 'Alto desde el margen (mm)', 0.5], ['conic', 'Conicidad por pared (°)', 0.5], ['collar', 'Alto del collar (mm)', 0.1], ['hombro', 'Hombro: cuánto se retira la pared (mm)', 0.05]] as const).map(([k, et, paso]) => (
                                <label key={k} className="flex items-center justify-between gap-2">
                                    <span className="text-muted">{et}</span>
                                    <input id={`tele-${k}`} type="number" step={paso} value={teleCfg[k]}
                                           onChange={(e) => { setTeleCfg((p) => ({ ...p, [k]: Number(e.target.value) })); setTele(null); }}
                                           className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                </label>
                            ))}
                            <input id="tele-fuente-primaria" value={teleCfg.fuentePri} placeholder="Fuente de la primaria (material, protocolo del laboratorio)"
                                   onChange={(e) => setTeleCfg((p) => ({ ...p, fuentePri: e.target.value }))}
                                   className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                            <div className="font-semibold pt-1">Secundaria</div>
                            {([['radial', 'Espacio en la pared (mm)', 0.01], ['oclusal', 'Espacio arriba (mm)', 0.01], ['espesor', 'Espesor (mm)', 0.05]] as const).map(([k, et, paso]) => (
                                <label key={k} className="flex items-center justify-between gap-2">
                                    <span className="text-muted">{et}</span>
                                    <input id={`tele-${k}`} type="number" step={paso} value={teleCfg[k]}
                                           onChange={(e) => { setTeleCfg((p) => ({ ...p, [k]: Number(e.target.value) })); setTele(null); }}
                                           className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                </label>
                            ))}
                            <input id="tele-fuente-secundaria" value={teleCfg.fuenteSec} placeholder="Fuente de la secundaria (material, sistema)"
                                   onChange={(e) => setTeleCfg((p) => ({ ...p, fuenteSec: e.target.value }))}
                                   className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                            <div className="font-semibold pt-1">Criterios que se controlan</div>
                            {([['espMin', 'Espesor mínimo de la primaria (mm)', 0.05], ['altoMin', 'Alto mínimo de la pared (mm)', 0.5], ['conicMin', 'Conicidad mínima (°)', 0.5], ['conicMax', 'Conicidad máxima (°)', 0.5]] as const).map(([k, et, paso]) => (
                                <label key={k} className="flex items-center justify-between gap-2">
                                    <span className="text-muted">{et}</span>
                                    <input id={`tele-${k}`} type="number" step={paso} value={teleCfg[k]}
                                           onChange={(e) => { setTeleCfg((p) => ({ ...p, [k]: Number(e.target.value) })); setTele(null); }}
                                           className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                </label>
                            ))}
                            <input id="tele-fuente-criterios" value={teleCfg.fuenteCrit} placeholder="Fuente de los criterios (literatura, fabricante)"
                                   onChange={(e) => setTeleCfg((p) => ({ ...p, fuenteCrit: e.target.value }))}
                                   className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                            <button id="tele-armar" onClick={armarTele} disabled={armandoTele}
                                    className="w-full h-8 rounded-lg btn-primario font-bold text-[12px] disabled:opacity-50">
                                {armandoTele ? 'Armando las dos coronas…' : 'Armar la telescópica'}
                            </button>
                            {errorTele && <div className="text-[11px] text-riesgo">{errorTele}</div>}
                            <div id="tele-eje-comun" className="rounded-lg border border-line p-2 space-y-1 text-[11px]">
                                <div className="font-semibold text-[12px]">Eje común (varios pilares del mismo removible)</div>
                                <div className="text-muted">Armá cada pilar y anotalo; con dos o más, el eje que menos retención deja en todos sale de los muñones y las siguientes se arman con ése: las paredes quedan paralelas.</div>
                                {tele?.medidas.eje && (
                                    <button id="tele-anotar" onClick={anotarPilarTele}
                                            className="w-full h-7 rounded-md bg-surface border border-line font-semibold">Anotar el pilar {fdi}</button>
                                )}
                                {pilaresTele.length > 0 && (
                                    <div className="flex flex-wrap gap-1 items-center">
                                        Anotados: {pilaresTele.map((p) => (
                                            <button key={`${p.malla}-${p.fdi}`} title="Sacarlo" onClick={() => { setPilaresTele((ps) => ps.filter((q) => q !== p)); setEjeComunTele(null); }}
                                                    className="px-1.5 h-5 rounded-full bg-surface border border-line tabular-nums">{p.fdi} ×</button>
                                        ))}
                                    </div>
                                )}
                                {pilaresTele.length >= 2 && (
                                    <button id="tele-calcular-eje" onClick={() => void calcularEjeComunTele()}
                                            className="w-full h-7 rounded-md bg-surface border border-line font-semibold">Calcular el eje común ({pilaresTele.length} pilares)</button>
                                )}
                                {ejeComunTele && (<>
                                    <div id="tele-eje-detalle" className="text-muted">Eje común: {ejeComunTele.detalle}.</div>
                                    <label className="flex items-center gap-1.5"><input id="tele-usar-eje" type="checkbox" checked={usarEjeComun}
                                        onChange={(e) => { setUsarEjeComun(e.target.checked); setTele(null); }} />Armar con el eje común</label>
                                </>)}
                            </div>
                            {tele && (
                                <div id="tele-medido" className="text-[11px] space-y-0.5">
                                    <div className="flex gap-1 pb-1">
                                        {(['primaria', 'secundaria'] as const).map((k) => (
                                            <button key={k} id={`tele-ver-${k}`} aria-pressed={verTele === k} onClick={() => setVerTele(k)}
                                                    className={`px-2 h-6 rounded-full font-bold ${verTele === k ? 'btn-primario' : 'text-muted hover:text-body'}`}>
                                                Ver la {k}
                                            </button>
                                        ))}
                                    </div>
                                    <div>Pared: <b>{tele.medidas.conicidad_grados?.toFixed(1) ?? '—'}°</b> por pared, <b>{tele.medidas.alto_retentivo_mm.toFixed(1)} mm</b> de alto · cemento real {(1000 * tele.medidas.cemento_minimo_mm).toFixed(0)} µm</div>
                                    <div>Primaria: <b>{tele.medidas.espesor_primaria_pared_mm?.toFixed(2) ?? '—'} mm</b> en la pared, {tele.medidas.espesor_primaria_oclusal_mm?.toFixed(2) ?? '—'} arriba</div>
                                    <div>Secundaria: <b>{tele.medidas.espesor_secundaria_mm?.toFixed(2) ?? '—'} mm</b> · espacio {(1000 * (tele.medidas.espacio_radial_mm ?? 0)).toFixed(0)} µm en la pared y {(1000 * (tele.medidas.espacio_oclusal_mm ?? 0)).toFixed(0)} arriba</div>
                                    <div>Escalón contra el collar: {tele.medidas.escalon_mm == null ? '—' : `${tele.medidas.escalon_mm.toFixed(2)} mm`}</div>
                                    <div className={tele.aprueba ? 'text-ok font-semibold' : 'text-riesgo font-semibold'}>{tele.aprueba ? 'Aprueba' : 'No aprueba'}{tele.medidas.cerradas ? '' : ' · una corona no cerró'}</div>
                                    {tele.avisos.map((x) => <div key={x} className="text-riesgo">{x}</div>)}
                                    <a id="tele-stl-primaria" href={archivoDelMotor(tele.primaria.stl)} download className="block text-acento font-semibold">Bajar la primaria (STL)</a>
                                    <a id="tele-stl-secundaria" href={archivoDelMotor(tele.secundaria.stl)} download className="block text-acento font-semibold">Bajar la secundaria (STL)</a>
                                </div>
                            )}
                        </div>
                    )}
                    {activo === 'solido' && tipo !== 'perno' && tipo !== 'telescopica' && (corona?.stl || margen?.aprueba) && (
                        <div className={`absolute top-3 left-3 w-[300px] max-h-[calc(100%-1.5rem)] overflow-y-auto p-3 rounded-2xl vidrio space-y-2 text-[12px] ${panelPlegado ? 'hidden' : ''}`}>
                            <div className="flex gap-1">
                                {([['corona', 'Corona'], ['carilla', 'Carilla'], ['incrustacion', 'Incrustación'], ['onlay', 'Onlay']] as const).map(([k, et]) => (
                                    <button key={k} id={`tipo-${k}`} disabled={armando || !!puenteMedido || (k !== 'carilla' && !corona?.stl)}
                                            onClick={() => { if (k !== tipo) { setTipo(k); setSolido(null); setErrorSolido(null); } }}
                                            className={`flex-1 h-7 px-0.5 rounded-md border border-line font-semibold text-[11px] disabled:opacity-50 ${tipo === k ? 'btn-primario' : 'bg-surface'}`}>{et}</button>
                                ))}
                            </div>
                            {tipo === 'corona' && !puenteMedido && (
                                <div className="space-y-1.5">
                                    <div className="font-bold flex items-center gap-1.5"><span className="material-symbols-outlined text-[16px] text-acento">layers</span>Estructura</div>
                                    <div className="flex gap-1">
                                        {([['anatomica', 'Anatómica'], ['reducida', 'Reducida'], ['cofia', 'Cofia']] as const).map(([k, et]) => (
                                            <button key={k} id={`estructura-${k}`} disabled={armando} aria-pressed={estructura === k}
                                                    onClick={() => { if (k !== estructura) { setEstructura(k); setSolido(null); setErrorEstructura(null); } }}
                                                    className={`flex-1 h-7 rounded-md border border-line font-semibold text-[11px] disabled:opacity-50 ${estructura === k ? 'btn-primario' : 'bg-surface'}`}>{et}</button>
                                        ))}
                                    </div>
                                    <div className="text-[11px] text-muted">
                                        {estructura === 'anatomica' ? 'La corona entera, de un solo material.'
                                            : estructura === 'reducida' ? 'Para estratificar: la corona achicada lo que va a ocupar la cerámica de recubrimiento, pareja en toda la pieza. Nunca baja del espesor mínimo del material sobre el muñón: ahí la cerámica queda más fina.'
                                            : 'Cáscara pareja del espesor mínimo del material (más el cemento) sobre el muñón; la anatomía la da después la cerámica.'}
                                    </div>
                                    {estructura === 'reducida' && (
                                        <>
                                            <label className="flex items-center justify-between gap-2">
                                                <span className="text-muted">Lugar para la cerámica (mm)</span>
                                                <input id="estructura-mm" type="number" step={0.1} min={0.1} max={2.9} value={reduccion.mm}
                                                       onChange={(e) => { setReduccion((r) => ({ ...r, mm: Number(e.target.value) })); setSolido(null); }}
                                                       className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                            </label>
                                            <input id="estructura-fuente" value={reduccion.fuente} placeholder="Fuente: el fabricante de la cerámica de recubrimiento"
                                                   onChange={(e) => setReduccion((r) => ({ ...r, fuente: e.target.value }))}
                                                   className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                        </>
                                    )}
                                    {estructura !== 'anatomica' && (
                                        <>
                                            <label className="flex items-center justify-between gap-2">
                                                <span className="text-muted">Capa máxima sin apoyo (mm, opcional)</span>
                                                <input id="estructura-capa" type="number" step={0.1} min={0} value={reduccion.capa_max_mm}
                                                       onChange={(e) => setReduccion((r) => ({ ...r, capa_max_mm: Number(e.target.value) }))}
                                                       className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                            </label>
                                            {reduccion.capa_max_mm > 0 && (
                                                <input id="estructura-fuente-capa" value={reduccion.fuente_capa} placeholder="Fuente de esa capa máxima"
                                                       onChange={(e) => setReduccion((r) => ({ ...r, fuente_capa: e.target.value }))}
                                                       className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                            )}
                                        </>
                                    )}
                                    {errorEstructura && <div className="text-[11px] text-riesgo">{errorEstructura}</div>}
                                    {solido?.capa_ceramica && (
                                        <div id="estructura-capa-medida" className="text-[11px] space-y-0.5">
                                            <div>Lugar que queda para la cerámica: <b>{solido.capa_ceramica.mediana_mm.toFixed(2)} mm</b> (de {solido.capa_ceramica.p5_mm.toFixed(2)} a {solido.capa_ceramica.p95_mm.toFixed(2)}; máx. {solido.capa_ceramica.max_mm.toFixed(2)})</div>
                                            {solido.capa_ceramica.capa_maxima && (
                                                <div className={solido.capa_ceramica.capa_maxima.puntos_que_la_pasan ? 'text-riesgo' : 'text-ok'}>
                                                    {solido.capa_ceramica.capa_maxima.puntos_que_la_pasan
                                                        ? `Pasa los ${solido.capa_ceramica.capa_maxima.mm.toFixed(1)} mm en ${solido.capa_ceramica.capa_maxima.puntos_que_la_pasan} puntos`
                                                        : `Dentro de los ${solido.capa_ceramica.capa_maxima.mm.toFixed(1)} mm en toda la corona`}
                                                </div>
                                            )}
                                        </div>
                                    )}
                                </div>
                            )}
                            {tipo === 'corona' && !puenteMedido && estructura === 'anatomica' && (
                                <div id="provisorio" className="space-y-1.5">
                                    <label className="flex items-center gap-1.5 font-bold" title="Provisorio cáscara: se hace antes de tallar y se rebasa en el sillón">
                                        <input id="provisorio-activo" type="checkbox" checked={provisorio.activo} disabled={armando}
                                               onChange={(e) => { setProvisorio((p) => ({ ...p, activo: e.target.checked })); setSolido(null); setErrorEstructura(null); }} />
                                        Diente sin tallar (provisorio cáscara)
                                    </label>
                                    {provisorio.activo && (
                                        <>
                                            <div className="text-[11px] text-muted">El programa talla el diente en la computadora con estas reducciones y arma la cáscara por adentro de esa preparación. En el sillón se rebasa sobre el diente ya tallado.</div>
                                            <div className="flex gap-1">
                                                {([[true, 'Copiar el diente sano'], [false, 'La corona diseñada']] as const).map(([k, et]) => (
                                                    <button key={String(k)} id={`provisorio-${k ? 'copiar' : 'disenada'}`} disabled={armando} aria-pressed={provisorio.copiar === k}
                                                            onClick={() => { setProvisorio((p) => ({ ...p, copiar: k })); setSolido(null); }}
                                                            className={`flex-1 h-7 rounded-md border border-line font-semibold text-[11px] disabled:opacity-50 ${provisorio.copiar === k ? 'btn-primario' : 'bg-surface'}`}>{et}</button>
                                                ))}
                                            </div>
                                            <div className="text-[11px] text-muted">{provisorio.copiar ? 'Por afuera, la forma del diente tal como está hoy.' : 'Por afuera, la corona de «Corona» y «Oclusión»: tiene que cubrir el diente, o la pared queda fina.'}</div>
                                            {([['axial', 'Reducción axial (mm)', 0.1], ['oclusal', 'Reducción oclusal (mm)', 0.1], ['conv', 'Convergencia total (°)', 1]] as const).map(([k, et, paso]) => (
                                                <label key={k} className="flex items-center justify-between gap-2">
                                                    <span className="text-muted">{et}</span>
                                                    <input id={`provisorio-${k}`} type="number" step={paso} value={provisorio[k]}
                                                           onChange={(e) => { setProvisorio((p) => ({ ...p, [k]: Number(e.target.value) })); setSolido(null); }}
                                                           className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                                </label>
                                            ))}
                                            <input id="provisorio-fuente" value={provisorio.fuente} placeholder="Fuente de las reducciones (protocolo, literatura)"
                                                   onChange={(e) => setProvisorio((p) => ({ ...p, fuente: e.target.value }))}
                                                   className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                            {tallada && (
                                                <div id="provisorio-medido" className="text-[11px] space-y-0.5">
                                                    <div>Reducción real en el tercio medio: <b>{tallada.medidas.reduccion_mediana_mm.toFixed(2)} mm</b> (de {tallada.medidas.reduccion_p10_mm.toFixed(2)} a {tallada.medidas.reduccion_p90_mm.toFixed(2)})</div>
                                                    {tallada.avisos.map((x) => <div key={x} className="text-riesgo">{x}</div>)}
                                                    <a id="provisorio-stl" href={archivoDelMotor(tallada.stl)} download className="text-acento font-semibold">Bajar la arcada tallada (guía para tallar)</a>
                                                </div>
                                            )}
                                        </>
                                    )}
                                </div>
                            )}
                            {cavidad && <div className="text-[11px] text-muted">El margen es el borde de la cavidad. El intradós sigue el piso y las paredes al espaciador; la cara de afuera es la pieza de biblioteca ya en oclusión, recortada en el borde. {tipo === 'onlay' ? 'El onlay cubre cúspides: el espesor mínimo se levanta sobre ellas.' : 'La incrustación queda dentro de las paredes.'}</div>}
                            {tipo === 'carilla' && <div className="text-[11px] text-muted">El margen rodea la ventana vestibular. La carilla copia el diente de antes de tallar (Pre-Op o encerado), registrado por lo que no se talló, recortado en el margen; el eje de inserción (vestibular) lo propone la cáscara.</div>}
                            {tipo === 'carilla' && (
                                <div className="space-y-1.5">
                                    <div className="font-bold flex items-center gap-1.5"><span className="material-symbols-outlined text-[16px] text-acento">join</span>Pre-Op</div>
                                    <select id="preop-ruta" value={preopRuta} onChange={(e) => { setPreopRuta(e.target.value); setPreop(null); }}
                                            className="w-full h-7 rounded-md bg-surface border border-line px-1">
                                        <option value="">Elegir el escaneo de antes…</option>
                                        {(catalogo?.identificadas ?? []).filter((p) => p.rol === 'preop' || p.rol === 'encerado')
                                            .map((p) => <option key={p.ruta} value={p.ruta}>{p.etiqueta || p.archivo}</option>)}
                                    </select>
                                    <button id="preop-registrar" onClick={() => void registrarPreop()} disabled={!preopRuta || registrandoPreop || !margen?.aprueba}
                                            className="w-full h-7 rounded-md bg-surface border border-line font-semibold disabled:opacity-50">
                                        {registrandoPreop ? 'Registrando…' : 'Registrar contra la arcada tallada'}
                                    </button>
                                    {errorPreop && <div className="text-[11px] text-riesgo">{errorPreop}</div>}
                                    {preop && (
                                        <div id="preop-resultado" className="text-[11px] space-y-0.5">
                                            <div className={preop.aprueba ? 'text-ok font-semibold' : 'text-riesgo font-semibold'}>{preop.aprueba ? 'Registrado' : 'No se usa'}</div>
                                            <div className="text-muted">Lo no tallado: mediana {(preop.medido.mediana_mm * 1000).toFixed(0)} µm · {(preop.medido.bajo_01 * 100).toFixed(0)} % a menos de 0,1 mm · cubre {(preop.medido.cobertura * 100).toFixed(0)} %</div>
                                            {preop.avisos.map((a) => <div key={a} className="text-riesgo">{a}</div>)}
                                        </div>
                                    )}
                                </div>
                            )}
                            <div className="font-bold flex items-center gap-1.5"><span className="material-symbols-outlined text-[16px] text-acento">deployed_code</span>Cotas del material</div>
                            <label className="block">
                                <span className="text-muted">Espesor y conector del fabricante</span>
                                <select id="mat-fabricante" value="" onChange={(e) => {
                                    const m = MATERIALES_FABRICANTE[Number(e.target.value)];
                                    if (!m) return;
                                    const zona = fdi % 10 <= 3 ? 'anterior' : 'posterior';
                                    const min = tipo === 'carilla' ? m.carilla : m.corona?.[zona];
                                    const con = m.conector?.[zona];
                                    setFabricante(m);
                                    setNotaFabricante(min ? null : `${m.nombre}: el fabricante no indica ${tipo === 'carilla' ? 'carillas' : 'coronas'}; el espesor no se cambió.`);
                                    if (min) setMaterial((x) => ({ ...x, espesor_mm: min.mm, incremento_oclusal_mm: min.incremento_oclusal_mm ?? 0, fuente_espesor: min.nota ? `${min.fuente} (${min.nota})` : min.fuente }));
                                    setConectorPuente(conectorDe(m, zona, tramo ? tramo.orden.length + tramo.ponticos.length : 3));
                                    if (!con) setNotaFabricante((n) => [n, `${m.nombre}: el fabricante no indica puentes; el conector quedó vacío.`].filter(Boolean).join(' '));
                                }} className="mt-1 w-full h-7 rounded-md bg-surface border border-line px-1">
                                    <option value="">Elegir…</option>
                                    {MATERIALES_FABRICANTE.map((m, i) => <option key={m.nombre} value={i}>{m.nombre}</option>)}
                                </select>
                                <span className="block mt-1 text-[11px] text-muted">Carga sólo lo que da el fabricante, para la pieza {fdi} ({fdi % 10 <= 3 ? 'anterior' : 'posterior'}). El espaciador, el margen, la rampa y la fresa no están en sus instrucciones: van con tu fuente.</span>
                                {notaFabricante && <span id="mat-fabricante-nota" className="block mt-1 text-[11px] text-riesgo font-semibold">{notaFabricante}</span>}
                            </label>
                            <label className="block">
                                <span className="text-muted">Cargar valores de un material (borrador, sin fuente)</span>
                                <select id="mat-preset" value="" onChange={(e) => {
                                    const p = presets[Number(e.target.value)];
                                    if (p) setMaterial({ espaciador_um: Math.round(p.espaciador_mm * 1000), margen_um: Math.round(p.margen_mm * 1000),
                                        // la carilla tiene su propio mínimo en la lista (más fino que el de la corona)
                                        rampa_mm: p.rampa_mm, espesor_mm: tipo === 'carilla' ? p.espesor_carilla_mm : p.espesor_mm, fresa_mm: p.fresa_mm, incremento_oclusal_mm: 0, fuente: '', fuente_espesor: '' });
                                    if (p) setConectorPuente({ area_mm2: p.conector_mm2, fuente: '' });
                                }} className="mt-1 w-full h-7 rounded-md bg-surface border border-line px-1">
                                    <option value="">Elegir…</option>
                                    {presets.map((p, i) => <option key={p.nombre} value={i} title={p.descripcion}>{p.nombre}</option>)}
                                </select>
                                <span className="block mt-1 text-[11px] text-muted">Los valores vienen sin fuente: verificalos contra la IFU del fabricante y declarala abajo.</span>
                            </label>
                            {([['espaciador_um', 'Espaciador (µm)', 1], ['margen_um', 'Espacio en el margen (µm)', 1], ['rampa_mm', 'Rampa (mm)', 0.1],
                               ['espesor_mm', 'Espesor mínimo, paredes (mm)', 0.05], ['incremento_oclusal_mm', tipo === 'carilla' ? '+ en el tercio incisal (mm)' : '+ en el tercio oclusal o incisal (mm)', 0.05], ['fresa_mm', 'Radio de fresa (mm, 0 = sin compensar)', 0.05]] as const).map(([k, et, paso]) => (
                                <label key={k} className="flex items-center justify-between gap-2">
                                    <span className="text-muted">{et}</span>
                                    <input id={`mat-${k}`} type="number" step={paso} min={0} value={material[k]}
                                           onChange={(e) => setMaterial((m) => ({ ...m, [k]: Number(e.target.value) }))}
                                           className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                </label>
                            ))}
                            <label className="block">
                                <span className="text-muted">Fuente del espesor mínimo</span>
                                <input id="mat-fuente-espesor" value={material.fuente_espesor} onChange={(e) => setMaterial((m) => ({ ...m, fuente_espesor: e.target.value }))}
                                       placeholder="instrucciones del fabricante, página"
                                       className="mt-1 w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                            </label>
                            <div className="flex items-center justify-between gap-2" title="Opcional. Los CAD de laboratorio usan un mínimo propio en el margen que sube hasta el general; ninguna IFU leída lo da: sin fuente no se usa">
                                <span className="text-muted">Junto al margen (opcional): mínimo / hasta (mm)</span>
                                <span className="flex gap-1">
                                    {(['franja_min_mm', 'franja_transicion_mm'] as const).map((k) => (
                                        <input key={k} id={`mat-${k}`} type="number" step={0.05} min={0} value={material[k] ?? ''} placeholder="—"
                                               onChange={(e) => setMaterial((m) => ({ ...m, [k]: e.target.value === '' ? undefined : Number(e.target.value) }))}
                                               className="w-14 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                    ))}
                                </span>
                            </div>
                            {(material.franja_min_mm || material.franja_transicion_mm) ? (
                                <input id="mat-fuente-franja" value={material.fuente_franja ?? ''} onChange={(e) => setMaterial((m) => ({ ...m, fuente_franja: e.target.value }))}
                                       placeholder="fuente del mínimo junto al margen"
                                       className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                            ) : null}
                            <label className="block">
                                <span className="text-muted">Fuente del espaciador, margen, rampa y fresa</span>
                                <input id="mat-fuente" value={material.fuente} onChange={(e) => setMaterial((m) => ({ ...m, fuente: e.target.value }))}
                                       placeholder="protocolo del laboratorio o literatura"
                                       className="mt-1 w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                            </label>
                            <button onClick={() => void generarSolido()} disabled={armando}
                                    className="w-full h-8 rounded-md btn-primario font-bold disabled:opacity-50">
                                {armando ? 'Armando…' : 'Generar sólido'}
                            </button>
                            {solido && cascara.current && ejePropuesto(cascara.current).length === 3 && (() => {
                                const a = cascara.current.eje, b = ejePropuesto(cascara.current);
                                const grados = THREE.MathUtils.radToDeg(Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))));
                                return (
                                    <div id="eje-carilla" className="pt-2 mt-1 border-t border-line space-y-1.5">
                                        <div className="font-bold flex items-center justify-between">Eje de inserción
                                            <span className="font-semibold text-muted">{grados < 0.05 ? 'el propuesto' : `${grados.toFixed(1)}° del propuesto`}</span></div>
                                        <div className="flex gap-1">
                                            {([['izq', 'arrow_back', 'Inclinar a la izquierda'], ['der', 'arrow_forward', 'Inclinar a la derecha'],
                                               ['arriba', 'arrow_upward', 'Inclinar hacia arriba'], ['abajo', 'arrow_downward', 'Inclinar hacia abajo']] as const).map(([k, ic, t]) => (
                                                <button key={k} id={`eje-${k}`} title={t} aria-label={t} disabled={armando || modoEsculpir !== null}
                                                        onClick={() => inclinarEje(k)}
                                                        className="flex-1 h-7 rounded-md border border-line bg-surface disabled:opacity-50 inline-flex items-center justify-center">
                                                    <span className="material-symbols-outlined text-[16px]">{ic}</span></button>
                                            ))}
                                            <button id="eje-vista" title="Usar la dirección de la vista actual como eje de inserción" disabled={armando || modoEsculpir !== null} onClick={() => inclinarEje('vista')}
                                                    className="px-2 h-7 rounded-md border border-line bg-surface font-semibold disabled:opacity-50">Desde la vista</button>
                                            <button id="eje-propuesto" disabled={armando || modoEsculpir !== null || grados < 0.05} onClick={() => inclinarEje(null)}
                                                    className="px-2 h-7 rounded-md border border-line bg-surface font-semibold disabled:opacity-50">Propuesto</button>
                                        </div>
                                        {avisoEje && <div id="aviso-eje" className="text-[11px] text-riesgo font-semibold">{avisoEje}</div>}
                                        <div className="text-faint text-[11px]">{PASO_EJE}° por toque, hacia donde lo ves en pantalla; «Desde la vista» toma la dirección desde la que estás mirando. {tipo === 'carilla' ? 'La carilla' : 'La corona'} se vuelve a armar y se mide contra el eje nuevo (socavado, cemento, espesor){tipo === 'corona' ? '; «Muñón» en Inspección pinta lo que retiene del tallado contra ese eje' : ''}. Lo que se haya esculpido o reforzado se pierde.</div>
                                    </div>
                                );
                            })()}
                            {solido && cascara.current && (
                                <div className="pt-2 mt-1 border-t border-line space-y-2">
                                    <div className="font-bold">Inspección</div>
                                    <div className="flex gap-1">
                                        {([['espesor', 'Espesor'], ['socavado', 'Socavado'], ...(comoCorona ? [['munon', 'Muñón']] as const : []), ['antagonista', 'Antagonista'], ...(articulador?.de === cascara.current ? [['movimientos', 'Movim.']] as const : [])] as const).map(([k, et]) => (
                                            <button key={k} id={`insp-${k}`} disabled={armando || modoEsculpir !== null}
                                                    onClick={() => setInspeccion((i) => (i === k ? null : k))}
                                                    className={`flex-1 h-7 rounded-md border border-line font-semibold disabled:opacity-50 ${inspeccion === k ? 'btn-primario' : 'bg-surface'}`}>{et}</button>
                                        ))}
                                    </div>
                                    {inspeccion && resumenMapa && <div id="insp-resumen" className="text-[11px] text-muted">{resumenMapa}</div>}
                                    <div className="font-bold">Herramientas sobre la cáscara</div>
                                    <div className="flex gap-1.5">
                                        <button onClick={() => void herramienta((s) => s.suavizar(3))} disabled={armando}
                                                title="Suavizado anatómico: no toca el intradós ni baja del espesor mínimo"
                                                className="flex-1 h-7 rounded-md bg-surface border border-line font-semibold disabled:opacity-50">Suavizar</button>
                                        <button onClick={() => void herramienta((s) => {
                                                    // la carilla por zona corta por el eje largo con el que la midió el Motor; sin él, el mínimo solo
                                                    const el = solido?.espesor?.eje_largo?.eje;
                                                    if (tipo === 'carilla') return el?.length === 3 ? s.reforzar_espesor_eje(material.incremento_oclusal_mm, el[0], el[1], el[2]) : s.reforzar_espesor(0);
                                                    return s.reforzar_espesor(material.incremento_oclusal_mm);
                                                })} disabled={armando}
                                                title="Empuja hacia afuera lo que quedó por debajo del espesor mínimo del material"
                                                className="flex-1 h-7 rounded-md bg-surface border border-line font-semibold disabled:opacity-50">Reforzar espesor</button>
                                    </div>
                                    <label className="flex items-center justify-between gap-2">
                                        <span className="text-muted">Emergencia (µm, + abomba)</span>
                                        <input id="emergencia-um" type="number" step={25} value={emergencia.um}
                                               onChange={(e) => setEmergencia((x) => ({ ...x, um: Number(e.target.value) }))}
                                               className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                    </label>
                                    <input id="emergencia-fuente" value={emergencia.fuente} onChange={(e) => setEmergencia((x) => ({ ...x, fuente: e.target.value }))}
                                           placeholder="Fuente del perfil (pedido del profesional, protocolo)"
                                           className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                    <button onClick={() => void herramienta((s) => s.emergencia(emergencia.um / 1000, emergencia.fuente))} disabled={armando}
                                            className="w-full h-7 rounded-md bg-surface border border-line font-semibold disabled:opacity-50">Aplicar perfil de emergencia</button>
                                    {comoCorona && (
                                        <div id="canal-tornillo" className="pt-2 mt-1 border-t border-line space-y-1.5">
                                            <div className="font-bold">Corona sobre implante: canal del tornillo</div>
                                            <label className="flex items-center justify-between gap-2">
                                                <span className="text-muted">Diámetro (mm)</span>
                                                <input id="canal-diametro" inputMode="decimal" value={canal.diametro}
                                                       onChange={(e) => setCanal((x) => ({ ...x, diametro: e.target.value }))}
                                                       className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                            </label>
                                            <input id="canal-fuente" value={canal.fuente} onChange={(e) => setCanal((x) => ({ ...x, fuente: e.target.value }))}
                                                   placeholder="Fuente: sistema del implante (fabricante)"
                                                   className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                            <button id="canal-abrir" onClick={abrirCanal} disabled={armando || !canal.diametro.trim() || !canal.fuente.trim()}
                                                    title={implanteProyecto ? 'Por el eje del implante que trae el proyecto' : 'Por el eje de inserción y el centro del margen: es una propuesta, el eje tiene que ser el del implante'}
                                                    className="w-full h-7 rounded-md bg-surface border border-line font-semibold disabled:opacity-50">Abrir el canal</button>
                                            <div className="text-[11px] text-muted">
                                                {implanteProyecto ? `Eje: el del implante del proyecto (${implanteProyecto.archivo}).`
                                                    : 'Eje: el de inserción por el centro del margen (propuesta; el del implante lo confirma el técnico).'}
                                            </div>
                                            {solido.canal && (
                                                <div className="text-[11px] text-muted">
                                                    {solido.canal.atraviesa ? 'Atraviesa' : 'NO atraviesa'} · ⌀ {(2 * (solido.canal.radio_min_mm ?? 0)).toFixed(2).replace('.', ',')} mm
                                                    {solido.canal.pared_min_mm != null && <> · pared {solido.canal.pared_min_mm.toFixed(2).replace('.', ',')} mm</>}
                                                    {solido.canal.angulo_con_insercion_grados != null && <> · {solido.canal.angulo_con_insercion_grados.toFixed(1).replace('.', ',')}° del eje de inserción</>}
                                                </div>
                                            )}
                                        </div>
                                    )}
                                    {comoCorona && (
                                        <div id="anclaje" className="pt-2 mt-1 border-t border-line space-y-1.5">
                                            <div className="font-bold">Anclaje extracoronal (bola)</div>
                                            <div className="text-[11px] text-muted">Para retener una removible: una bola en un cuello, en la cara proximal. Es la forma genérica: las medidas son las del sistema que uses, con su fuente.</div>
                                            <div className="flex gap-1">
                                                {(['mesial', 'distal', 'punto'] as const).map((k) => (
                                                    <button key={k} id={`anclaje-${k}`} onClick={() => { setAnclajeCfg((x) => ({ ...x, lado: k })); setAnclaje(null); }}
                                                            className={`flex-1 h-7 rounded-md border border-line font-semibold ${anclajeCfg.lado === k ? 'btn-primario' : 'bg-surface'}`}>{k === 'mesial' ? 'Mesial' : k === 'distal' ? 'Distal' : 'Con un clic'}</button>
                                                ))}
                                            </div>
                                            {anclajeCfg.lado === 'punto' && (
                                                <div id="anclaje-punto" className="text-[11px] text-muted">
                                                    {anclajePunto ? 'Punto marcado. Otro clic sobre la corona lo cambia.' : 'Clic sobre la cara de la corona donde va el anclaje (proximal o axial, no la oclusal). Sale hacia afuera de esa cara.'}
                                                </div>
                                            )}
                                            {([['alto', 'Centro de la bola sobre el margen'], ['bola', 'Diámetro de la bola'], ['cuello', 'Diámetro del cuello'], ['largo', 'Largo del cuello (cara → centro)'], ['separacion', 'Separación mínima al reborde']] as const).filter(([k]) => !(k === 'alto' && anclajeCfg.lado === 'punto')).map(([k, et]) => (
                                                <label key={k} className="flex items-center justify-between gap-2">
                                                    <span className="text-muted">{et} (mm)</span>
                                                    <input id={`anclaje-${k}`} inputMode="decimal" value={anclajeCfg[k]}
                                                           onChange={(e) => { setAnclajeCfg((x) => ({ ...x, [k]: e.target.value })); setAnclaje(null); }}
                                                           className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                                </label>
                                            ))}
                                            <input id="anclaje-fuente" value={anclajeCfg.fuente} onChange={(e) => { setAnclajeCfg((x) => ({ ...x, fuente: e.target.value })); setAnclaje(null); }}
                                                   placeholder="Fuente: catálogo del sistema y su versión"
                                                   className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                            <button id="anclaje-armar" onClick={() => void armarAnclaje()}
                                                    disabled={armando || !anclajeCfg.fuente.trim() || (anclajeCfg.lado === 'punto' && !anclajePunto)
                                                        || [...(anclajeCfg.lado === 'punto' ? [] : ['alto']), 'bola', 'cuello', 'largo', 'separacion'].some((k) => !anclajeCfg[k as 'alto'].trim())}
                                                    className="w-full h-7 rounded-md bg-surface border border-line font-semibold disabled:opacity-50">Poner el anclaje</button>
                                            {errorAnclaje && <div className="text-[11px] text-riesgo font-semibold">{errorAnclaje}</div>}
                                            {anclaje && (
                                                <div id="anclaje-medido" className="text-[11px] space-y-0.5 tabular-nums">
                                                    <div className={`font-semibold ${anclaje.aprueba ? 'text-green-700' : 'text-riesgo'}`}>{anclaje.aprueba ? 'El anclaje aprueba' : 'El anclaje NO aprueba'}</div>
                                                    {anclaje.avisos.map((a, i) => <div key={i} className="text-riesgo">{a}</div>)}
                                                    {anclaje.lado && <div>Quedó {anclaje.lado}, con el centro a {anclaje.altura_sobre_margen_mm?.toFixed(2).replace('.', ',')} mm sobre el margen</div>}
                                                    <div>Bola ⌀ {anclaje.medido.diametro_bola_mm?.toFixed(2).replace('.', ',')} · cuello ⌀ {anclaje.medido.diametro_cuello_mm?.toFixed(2).replace('.', ',')} · retención {anclaje.medido.retencion_mm?.toFixed(2).replace('.', ',')} mm</div>
                                                    {anclaje.medido.separacion_reborde_mm != null && <div>Al reborde: {anclaje.medido.separacion_reborde_mm.toFixed(2).replace('.', ',')} mm (mín. {String(anclaje.cotas.separacion_reborde_mm).replace('.', ',')})</div>}
                                                    {anclaje.medido.al_antagonista_mm != null && <div>Al antagonista: {anclaje.medido.al_antagonista_mm.toFixed(2).replace('.', ',')} mm</div>}
                                                    <div>{anclaje.medido.estanca ? 'Estanca' : 'NO estanca'} · <a id="anclaje-stl" href={archivoDelMotor(anclaje.stl)} download className="text-acento font-semibold">Descargar STL</a></div>
                                                    <div className="text-muted">Medidas: {anclaje.cotas.fuente}. Medido por Motor/anclaje.py.</div>
                                                </div>
                                            )}
                                        </div>
                                    )}
                                    {antagonista && malla && (
                                        <PanelArticulador malla={malla.malla} antagonista={antagonista.archivo.replace(/\.[^.]+$/, '')} fdi={fdi}
                                                          posiciones={cascara.current.posiciones} deshabilitado={armando || modoEsculpir !== null}
                                                          onResultado={(x) => setArticulador(x && cascara.current ? { r: x, de: cascara.current } : null)}
                                                          onPose={setPoseAntagonista} />
                                    )}
                                    <div className="pt-2 mt-1 border-t border-line font-bold">Esculpir</div>
                                    <div className="grid grid-cols-3 gap-1">
                                        {([[0, 'Agregar'], [1, 'Quitar'], [2, 'Suavizar'], [3, 'Aplanar'], [4, 'Rellenar'], [5, 'Cuchillo'], [6, 'Subdividir'], ['morph', 'Morph'], ['tirar', 'Pintar y tirar'], ['disco', 'Disco'], ['mover', 'Mover'], ['zonas', 'Zonas']] as const).map(([k, et]) => (
                                            <button key={String(k)} id={`esculpir-${k}`} onClick={() => void empezarEsculpido(k)} aria-pressed={modoEsculpir === k}
                                                    title={TITULO_ESCULPIR[String(k)]}
                                                    className={`h-7 rounded-md border text-[11px] font-semibold ${modoEsculpir === k ? 'btn-primario border-acento' : 'bg-surface border-line'}`}>{et}</button>
                                        ))}
                                    </div>
                                    <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px]">
                                        <span className="text-muted">Dejar fijo:</span>
                                        <label className="flex items-center gap-1" title="Las puntas de las cúspides (lo más alto de cada cúspide sobre el eje de inserción) no se mueven con el pincel ni con el morph">
                                            <input id="fijar-cuspides" type="checkbox" checked={fijar.cuspides} disabled={!vivo}
                                                   onChange={(e) => cambiarFijar({ ...fijar, cuspides: e.target.checked })} />puntas de cúspides</label>
                                        <label className="flex items-center gap-1" title="El ecuador (la línea de mayor contorno respecto del eje de inserción) no se mueve con el pincel ni con el morph">
                                            <input id="fijar-ecuador" type="checkbox" checked={fijar.ecuador} disabled={!vivo}
                                                   onChange={(e) => cambiarFijar({ ...fijar, ecuador: e.target.checked })} />ecuador</label>
                                        {fijados != null && <span id="fijados" className="text-faint">{fijados} puntos fijos, en ámbar</span>}
                                    </div>
                                    <label className="flex items-center justify-between gap-2">
                                        <span className="text-muted">Radio {pincel.radio.toFixed(1)} mm</span>
                                        <input id="pincel-radio" type="range" min={0.5} max={4} step={0.1} value={pincel.radio}
                                               onChange={(e) => setPincel((x) => ({ ...x, radio: Number(e.target.value) }))} className="w-28" />
                                    </label>
                                    <label className="flex items-center justify-between gap-2">
                                        <span className="text-muted">Fuerza {Math.round(pincel.fuerza * 1000)} µm</span>
                                        <input id="pincel-fuerza" type="range" min={0.005} max={0.1} step={0.005} value={pincel.fuerza}
                                               onChange={(e) => setPincel((x) => ({ ...x, fuerza: Number(e.target.value) }))} className="w-28" />
                                    </label>
                                    {vivo && modoEsculpir === 'mover' && (
                                        <div className="space-y-1">
                                            {([['tz', 'Subir / bajar (mm)', -2, 2, 0.05], ['tx', 'Correr en X (mm)', -2, 2, 0.05], ['ty', 'Correr en Y (mm)', -2, 2, 0.05],
                                               ['rz', 'Girar sobre el eje (°)', -20, 20, 0.5], ['ancho', 'Escala del ancho', 0.8, 1.2, 0.01], ['alto', 'Escala del alto', 0.8, 1.2, 0.01]] as const).map(([k, et, lo, hi, st]) => (
                                                <label key={k} className="flex items-center justify-between gap-2">
                                                    <span className="text-muted">{et} <b className="tabular-nums text-body">{transf[k]}</b></span>
                                                    <input id={`transf-${k}`} type="range" min={lo} max={hi} step={st} value={transf[k]}
                                                           onChange={(e) => transformar({ ...transf, [k]: Number(e.target.value) })} className="w-24" />
                                                </label>
                                            ))}
                                            <div className="text-faint text-[11px]">En el marco de la pieza (Z = eje de inserción). El borde junto al margen y el intradós quedan fijos.</div>
                                            <button onClick={fijarTransformacion} className="w-full h-7 rounded-md bg-surface border border-line font-semibold">Fijar y seguir</button>
                                        </div>
                                    )}
                                    {vivo && modoEsculpir === 'disco' && (
                                        <div className="space-y-1">
                                            {!disco.colocado ? <div className="text-faint text-[11px]">Hacé clic sobre la cara donde va el disco: el plano arranca tangente ahí y corta hacia adentro.</div> : (<>
                                                {([['profundidad', 'Profundidad (mm)', 0, 2, 0.05], ['a', 'Inclinación A (°)', -40, 40, 1], ['b', 'Inclinación B (°)', -40, 40, 1], ['radio', 'Radio del disco (mm)', 0.5, 6, 0.1]] as const).map(([k, et, lo, hi, st]) => (
                                                    <label key={k} className="flex items-center justify-between gap-2">
                                                        <span className="text-muted">{et} <b className="tabular-nums text-body">{String(disco[k]).replace('.', ',')}</b></span>
                                                        <input id={`disco-${k}`} type="range" min={lo} max={hi} step={st} value={disco[k]}
                                                               onChange={(ev) => cortarDisco({ profundidad: disco.profundidad, a: disco.a, b: disco.b, radio: disco.radio, [k]: Number(ev.target.value) })} className="w-24" />
                                                    </label>
                                                ))}
                                                {disco.cortados != null && <div id="disco-resultado" className="text-[11px] text-muted">Cortó {disco.cortados} vértices{disco.frenados ? `; el espesor mínimo frenó ${disco.frenados}` : ''}.</div>}
                                                <button onClick={() => { esculpidor.current?.disco_soltar(); setDisco({ ...DISCO0, colocado: false }); }}
                                                        className="w-full h-7 rounded-md bg-surface border border-line font-semibold">Listo (colocar otro)</button>
                                            </>)}
                                        </div>
                                    )}
                                    {vivo && modoEsculpir === 'tirar' && (
                                        <div className="space-y-1">
                                            <div className="grid grid-cols-5 gap-1">
                                                {([['movil', 'Se mueve'], ['elastico', 'Elástico'], ['quieto', 'Quieto'], ['borrar', 'Borrar'], ['tirar', 'Tirar']] as const).map(([k, et]) => (
                                                    <button key={k} id={`tirar-${k}`} onClick={() => setSubTirar(k)} aria-pressed={subTirar === k}
                                                            className={`h-7 rounded-md border text-[11px] font-semibold ${subTirar === k ? 'btn-primario border-acento' : 'bg-surface border-line'}`}>{et}</button>
                                                ))}
                                            </div>
                                            <label className="flex items-center justify-between gap-2">
                                                <span className="text-muted">Banda elástica <b className="tabular-nums text-body">{banda.toFixed(1).replace('.', ',')} mm</b></span>
                                                <input id="tirar-banda" type="range" min={0} max={4} step={0.1} value={banda} onChange={(e) => cambiarBanda(Number(e.target.value))} className="w-24" />
                                            </label>
                                            <div className="text-faint text-[11px]">Pintá en verde lo que se mueve (Shift: rojo, lo quieto), elegí «Tirar» y arrastrá: lo verde va con el mouse, la banda lo acompaña en degradé y lo rojo no se mueve. Si pintás en amarillo lo elástico, la banda es ésa (se apaga en su borde) y no la automática. Con Shift se tira sólo a lo largo de la normal. El borde junto al margen y el intradós quedan fijos, y nada baja del espesor mínimo. {pintados > 0 && <span id="tirar-pintados">{pintados} vértices pintados.</span>}</div>
                                            <div className="flex gap-1.5">
                                                <button onClick={limpiarPintura} className="flex-1 h-7 rounded-md bg-surface border border-line font-semibold">Limpiar pintura</button>
                                            </div>
                                        </div>
                                    )}
                                    {vivo && modoEsculpir === 'zonas' && (
                                        <div className="space-y-1">
                                            {([['cuspides', 'Cúspides: subir / bajar (mm)', 1.5], ['fosa', 'Fosa: llenar / ahondar (mm)', 1.2], ['ecuador', 'Ecuador: abombar / adelgazar (mm)', 1.2]] as const).map(([k, et, lim]) => (
                                                <label key={k} className="flex items-center justify-between gap-2">
                                                    <span className="text-muted">{et} <b className="tabular-nums text-body">{zonas[k]}</b></span>
                                                    <input id={`zonas-${k}`} type="range" min={-lim} max={lim} step={0.05} value={zonas[k]}
                                                           onChange={(e) => modelarZonas({ ...zonas, [k]: Number(e.target.value) })} className="w-24" />
                                                </label>
                                            ))}
                                            <label className="flex items-center justify-between gap-2" title="Aplana las puntas de las cúspides en facetas, como el desgaste: 0 en punta, más mm más planas">
                                                <span className="text-muted">Abrasión {fdi % 10 <= 3 ? 'del borde incisal' : 'de las cúspides'} (mm) <b className="tabular-nums text-body">{abrasionMm}</b></span>
                                                <input id="zonas-abrasion" type="range" min={0} max={1.5} step={0.05} value={abrasionMm}
                                                       onChange={(e) => abradir(Number(e.target.value))} className="w-24" />
                                            </label>
                                            {puntasAbrasion === 0 && abrasionMm > 0 && <div className="text-[11px] text-riesgo">No se encontraron puntas de cúspide para aplanar.</div>}
                                            <div className="text-faint text-[11px]">Por zonas de la anatomía, en el marco de la pieza. El borde junto al margen y el intradós quedan fijos, y nada baja del espesor mínimo.</div>
                                            <button onClick={fijarTransformacion} className="w-full h-7 rounded-md bg-surface border border-line font-semibold">Fijar y seguir</button>
                                        </div>
                                    )}
                                    {vivo && (
                                        <>
                                            <div className="text-faint text-[11px]">Arrastrá sobre la corona; afuera de ella, la vista gira. Ni el pincel ni el morph tocan el intradós ni bajan del espesor mínimo. Shift invierte (Agregar ↔ Quitar, Suavizar → Aplanar; en el morph, sólo a lo largo de la normal); Shift + rueda cambia el radio; Ctrl+Z / Ctrl+Y deshacen y rehacen.</div>
                                            <div className="flex gap-1.5">
                                                <button onClick={deshacerEsculpido} disabled={!trazos}
                                                        className="flex-1 h-7 rounded-md bg-surface border border-line font-semibold disabled:opacity-50">Deshacer ({trazos})</button>
                                                <button id="esculpir-rehacer" onClick={rehacerEsculpido} disabled={!rehechos}
                                                        className="flex-1 h-7 rounded-md bg-surface border border-line font-semibold disabled:opacity-50">Rehacer ({rehechos})</button>
                                                <button onClick={descartarEsculpido}
                                                        className="flex-1 h-7 rounded-md bg-surface border border-line font-semibold">Descartar</button>
                                            </div>
                                            <button id="esculpir-recortar" onClick={() => void recortarEsculpido()}
                                                    title="Lo que quedó más cerca de los vecinos o del antagonista que las distancias del paso Oclusión (o metido en ellos) sale hasta esa distancia. Junto al margen no se toca y el espesor mínimo manda. Se deshace como un trazo"
                                                    className="w-full h-7 rounded-md bg-surface border border-line font-semibold">Recortar contra vecinos y antagonista</button>
                                            {recorte && <div id="esculpir-recorte" className="text-[11px] text-muted">{recorte}</div>}
                                            <button onClick={() => void terminarEsculpido()} disabled={armando}
                                                    className="w-full h-8 rounded-md btn-primario font-bold disabled:opacity-50">Terminar y medir</button>
                                        </>
                                    )}
                                </div>
                            )}
                        </div>
                    )}

                    {/* EL PUENTE: pilares guardados → tramo validado por el Motor → «Armar puente» (`armarPuente`). Cada cota con su fuente. */}
                    {activo === 'solido' && tipo === 'corona' && !midiendo && (oclusion?.stl || pilaresFdi.length > 0) && (
                        <div id="panel-puente" className="absolute top-3 right-3 w-[300px] max-h-[calc(100%-1.5rem)] overflow-y-auto p-3 rounded-2xl vidrio space-y-2 text-[12px]">
                            <div className="font-bold flex items-center gap-1.5"><span className="material-symbols-outlined text-[16px] text-acento">link</span>Puente</div>
                            <div className="text-[11px] text-muted">Diseñá cada pilar como una corona (margen, corona, oclusión) y guardalo. Los dientes entre pilares de la misma arcada son los pónticos (uno o varios por hueco; puede haber pilar intermedio).</div>
                            <button id="puente-guardar" onClick={() => void guardarPilar()} disabled={!oclusion?.stl || armandoPuente}
                                    className="w-full h-7 rounded-md bg-surface border border-line font-semibold disabled:opacity-50">Guardar el {fdi} como pilar</button>
                            {pilaresFdi.length > 0 && (
                                <div className="flex flex-wrap gap-1">
                                    {pilaresFdi.map((f) => (
                                        <span key={f} className="inline-flex items-center gap-1 h-6 px-2 rounded-md bg-surface border border-line font-semibold">
                                            pilar {f}
                                            <button onClick={() => quitarPilar(f)} disabled={armandoPuente} title="Quitar" className="text-muted hover:text-body">×</button>
                                        </span>
                                    ))}
                                </div>
                            )}
                            {pilaresFdi.length >= 2 && !tramo && <div className="text-[11px] text-riesgo">Los pilares tienen que estar en la misma arcada y con al menos un diente entre dos de ellos (el póntico).</div>}
                            {tramo && planPuente && (
                                <div id="puente-plan" className={`text-[11px] ${planPuente.aprueba ? 'text-ok' : 'text-riesgo'}`}>
                                    {tramo.orden.flatMap((f, k) => [f, ...(tramo.tramos[k] ?? [])]).join('-')} (póntico{tramo.ponticos.length > 1 ? 's' : ''} {tramo.ponticos.join(', ')}): {planPuente.aprueba ? 'el Motor aprueba el tramo' : planPuente.avisos.join(' ')}
                                </div>
                            )}
                            {tramo && (
                                <>
                                    <label className="flex items-center justify-between gap-2">
                                        <span className="text-muted">Área mínima del conector (mm²)</span>
                                        <input id="puente-area" type="number" step={0.5} min={0} value={conectorPuente.area_mm2}
                                               onChange={(e) => setConectorPuente((c) => ({ ...c, area_mm2: Number(e.target.value) }))}
                                               className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                    </label>
                                    <input id="puente-area-fuente" value={conectorPuente.fuente} onChange={(e) => setConectorPuente((c) => ({ ...c, fuente: e.target.value }))}
                                           placeholder="Fuente del área (IFU del material, literatura)"
                                           className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                    <label className="flex items-center gap-1.5">
                                        <input id="puente-encia" type="checkbox" checked={enciaPuente.usar} onChange={(e) => setEnciaPuente((x) => ({ ...x, usar: e.target.checked }))} />
                                        <span>Apoyar el póntico sobre la encía</span>
                                    </label>
                                    {enciaPuente.usar && (
                                        <>
                                            <label className="flex items-center justify-between gap-2">
                                                <span className="text-muted">Separación (mm, − comprime)</span>
                                                <input id="puente-encia-mm" type="number" step={0.05} min={-0.6} max={0.6} value={enciaPuente.separacion_mm}
                                                       onChange={(e) => setEnciaPuente((x) => ({ ...x, separacion_mm: Number(e.target.value) }))}
                                                       className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                            </label>
                                            <input id="puente-encia-fuente" value={enciaPuente.fuente} onChange={(e) => setEnciaPuente((x) => ({ ...x, fuente: e.target.value }))}
                                                   placeholder="Fuente de la separación (protocolo, literatura)"
                                                   className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                        </>
                                    )}
                                    <div className="text-[11px] text-faint">Usa las cotas del material de la izquierda y las distancias de «Oclusión».</div>
                                    <button id="puente-armar" onClick={() => void armarElPuente()} disabled={armandoPuente || !planPuente?.aprueba}
                                            className="w-full h-8 rounded-md btn-primario font-bold disabled:opacity-50">{armandoPuente ? 'Armando el puente…' : 'Armar puente'}</button>
                                </>
                            )}
                            {errorPuente && <div className="text-[11px] text-riesgo">{errorPuente}</div>}
                            {pasosPuente.length > 0 && (
                                <ol id="puente-pasos" className="space-y-1 pt-1 border-t border-line">
                                    {pasosPuente.map((x, i) => (
                                        <li key={i}>
                                            <div className={`font-semibold ${x.ok ? 'text-ok' : 'text-riesgo'}`}>{x.ok ? '✓' : '✗'} {x.titulo}</div>
                                            <div className="text-[11px] text-muted break-words">{x.detalle}</div>
                                        </li>
                                    ))}
                                </ol>
                            )}
                            {puenteMedido && (
                                <div id="encia-rosa" className="space-y-1 pt-1 border-t border-line">
                                    <div className="font-semibold">Encía rosa del puente</div>
                                    <div className="text-[11px] text-faint">Cuando se perdió encía y hueso: la encía artificial debajo de los dientes del puente, hasta el reborde.</div>
                                    {([['cubre_mm', 'Encía sobre el cuello (mm)'], ['separacion_mm', 'Separación al reborde (mm)'], ['papila_mm', 'Papila, festoneado (mm, opcional)']] as const).map(([k, et]) => (
                                        <label key={k} className="flex items-center justify-between gap-2">
                                            <span className="text-muted">{et}</span>
                                            <input id={`encia-rosa-${k}`} inputMode="decimal" value={enciaRosa[k]} onChange={(e) => setEnciaRosa((x) => ({ ...x, [k]: e.target.value }))}
                                                   className="w-20 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums" />
                                        </label>
                                    ))}
                                    <label className="flex items-center gap-1.5" title="Toca sólo la cresta y sube hacia vestibular y lingual, para que pase el hilo dental (superficie interna convexa, sin concavidades)">
                                        <input id="encia-rosa-convexa" type="checkbox" checked={enciaRosa.convexa} onChange={(e) => setEnciaRosa((x) => ({ ...x, convexa: e.target.checked }))} />
                                        <span>Cara de abajo convexa (higiénica)</span>
                                    </label>
                                    <input id="encia-rosa-fuente" value={enciaRosa.fuente} onChange={(e) => setEnciaRosa((x) => ({ ...x, fuente: e.target.value }))}
                                           placeholder="Fuente de las cotas (protocolo, literatura)"
                                           className="w-full h-7 rounded-md bg-surface border border-line px-1.5" />
                                    <button id="encia-rosa-armar" onClick={() => void armarEnciaRosa()}
                                            disabled={armandoEnciaRosa || !enciaRosa.cubre_mm.trim() || !enciaRosa.separacion_mm.trim() || !enciaRosa.fuente.trim()}
                                            className="w-full h-8 rounded-md btn-primario font-bold disabled:opacity-50">{armandoEnciaRosa ? 'Armando la encía (alrededor de un minuto)…' : 'Armar la encía'}</button>
                                    {errorEnciaRosa && <div className="text-[11px] text-riesgo">{errorEnciaRosa}</div>}
                                    {enciaRosaHecha && (
                                        <div id="encia-rosa-resultado" className="space-y-1">
                                            <div className={`font-semibold ${enciaRosaHecha.aprueba ? 'text-ok' : 'text-riesgo'}`}>
                                                {enciaRosaHecha.aprueba ? '✓ el Motor la aprueba' : '✗ el Motor no la aprueba'} · {enciaRosaHecha.estanca ? 'estanca' : 'NO estanca'}{enciaRosaHecha.volumen_mm3 != null ? ` · ${enciaRosaHecha.volumen_mm3} mm³` : ''}
                                            </div>
                                            {enciaRosaHecha.medido?.separacion && (
                                                <div className="text-[11px] text-muted">separación al reborde: mínima {enciaRosaHecha.medido.separacion.min_mm.toFixed(2)} mm, mediana {enciaRosaHecha.medido.separacion.mediana_mm.toFixed(2)} mm · {enciaRosaHecha.medido.pedazos} pedazo(s)</div>
                                            )}
                                            {enciaRosaHecha.medido?.base?.concavidad_max_mm != null && (
                                                <div className="text-[11px] text-muted">cara de abajo: se hunde hasta {enciaRosaHecha.medido.base.concavidad_max_mm.toFixed(2)} mm en un corte vestíbulo-lingual</div>
                                            )}
                                            {enciaRosaHecha.avisos.map((x, i) => <div key={i} className="text-[11px] text-riesgo break-words">{x}</div>)}
                                            {enciaRosaHecha.archivo && (
                                                <label className="flex items-center gap-1.5">
                                                    <input id="encia-rosa-ver" type="checkbox" checked={verEnciaRosa} onChange={(e) => setVerEnciaRosa(e.target.checked)} />
                                                    <span>Ver la encía rosa (en lugar del puente)</span>
                                                </label>
                                            )}
                                            {enciaRosaHecha.stl && <div className="text-[11px] text-faint break-words">STL: {enciaRosaHecha.stl.encia} · {enciaRosaHecha.stl.entera}</div>}
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>
                    )}

                    {activo === 'corona' && antagonista && (
                        <div className="absolute top-[52px] left-3 flex items-center gap-1.5 px-2.5 h-[26px] rounded-lg bg-app/85 backdrop-blur border border-line text-[11px] text-muted">
                            <span className="material-symbols-outlined text-[14px]">
                                compare_arrows
                            </span>
                            Oclusal desde
                            <span className="font-bold text-body">{antagonista.etiqueta}</span>
                        </div>
                    )}

                    {/* El paso «Caso» TAPA el lienzo hasta que hay una malla abierta: antes
                        de elegir un archivo no hay geometría del paciente que mostrar, y poner
                        una de ejemplo mientras se decide cuál es la arcada es enseñar la pieza
                        equivocada en la única pantalla donde se mira geometría. Con una malla
                        abierta se corre a una columna, porque ahí sí hay qué ver. Mientras se edita
                        la malla se va: al lado del editor dejaba 60 px de lienzo a 1024 de ancho y el
                        editor salía cortado por el borde (11/12). */}
                    {activo === 'caso' && !(editando && malla) && (
                        <CasoCAD
                            angosta={!!malla}
                            carpeta={carpeta} onCarpeta={setCarpeta}
                            catalogo={catalogo} error={errorCaso} cargando={leyendo} subiendo={subiendo}
                            abierta={abierta?.ruta ?? null}
                            onCatalogar={() => { casoSubido.current = null; void catalogar(); }} onSubir={(a) => void subir(a)}
                            onNuevo={nuevoCaso} onAbrir={abrir}
                            onAbrirConMargen={(q) => {
                                const pieza = catalogo && [...catalogo.identificadas, ...catalogo.sin_identificar].find((x) => x.archivo === q.escaneo);
                                if (!pieza || !q.margen) return;
                                setFdi(q.fdi);
                                if (q.tipo === 'carilla' || q.tipo === 'corona') setTipo(q.tipo); else if (q.tipo === 'incrustacion') setTipo('incrustacion');
                                setMargenProyecto({ archivo: pieza.archivo, puntos: q.margen });
                                void abrir(pieza);
                            }}
                        />
                    )}
                </div>

                <PanelPasoCAD
                    porton={porton(solido, envio, puenteMedido)}
                    plegado={pasoPlegado}
                    onPlegar={(v) => { setPasoPlegado(v); try { localStorage.setItem('cad.panel-plegado', v ? '1' : ''); } catch { /* sin almacenamiento */ } }}
                    paso={tipo === 'carilla' && paso.ayudaCarilla ? { ...paso, ayuda: paso.ayudaCarilla } : paso}
                    tono={TONO[paso.id]}
                    resultado={res}
                    bloqueo={bloqueo}
                    confirmado={listos.has(activo)}
                    onConfirmar={confirmar}
                />
            </div>

            {/* LA BARRA DEL PORTÓN: ahora vive en el panel del paso (y plegado, en su pastilla), siempre a la vista. */}
            {tour === 'bienvenida' && <BienvenidaCAD onModo={cambiarTour} />}
            {tour === 'recorrido' && <RecorridoCAD onModo={cambiarTour} />}
            {reportando && (
                <ReportarCAD paso={PASOS.find((p) => p.id === activo)?.titulo ?? activo}
                             motor={motorCaido ? 'caído' : capacidades ? `Python ${capacidades.python}` : 'sin respuesta'}
                             onCerrar={() => setReportando(false)} />
            )}
        </div>
    );
};

/** Las otras pantallas de trabajo (férula, barra, encerado, disco): el instalador no tiene barra de direcciones. */
const MenuTrabajos: React.FC = () => {
    // La cabecera recorta lo que se sale (`overflow-hidden`, por el brillo) y tiene `transform` (la entrada): el menú va
    // por un portal al `.estudio` (ahí viven las variables del tema; en `body` saldría con los colores del modo oscuro
    // del sistema), `fixed` debajo del botón.
    const [abierto, setAbierto] = useState<{ top: number; right: number; en: Element } | null>(null);
    useEffect(() => {
        if (!abierto) return;
        const cerrar = () => setAbierto(null);
        window.addEventListener('click', cerrar);
        return () => window.removeEventListener('click', cerrar);
    }, [abierto]);
    return (
        <span className="relative">
            <button id="menu-trabajos" onClick={(e) => {
                        e.stopPropagation();
                        const r = e.currentTarget.getBoundingClientRect();
                        const en = e.currentTarget.closest('.estudio') ?? document.body;
                        setAbierto((a) => (a ? null : { top: r.bottom + 8, right: innerWidth - r.right, en }));
                    }} aria-expanded={!!abierto}
                    title="Otros trabajos: férula, barra sobre implantes, encerado, disco de fresado"
                    className={`relative flex items-center gap-1.5 pl-2.5 pr-2 h-[30px] rounded-full text-[12px] font-bold ring-1 ${
                        abierto ? 'bg-white text-[#0d3d9e] ring-white' : 'bg-white/12 ring-white/25 hover:bg-white/20'}`}>
                <span className="material-symbols-outlined text-[17px]">apps</span>
                Trabajos
                <span className="material-symbols-outlined text-[17px]">expand_more</span>
            </button>
            {abierto && createPortal(
                <div style={{ top: abierto.top, right: abierto.right }} className="fixed z-50 w-[300px] p-1.5 rounded-2xl bg-surface ring-1 ring-line shadow-2xl text-body">
                    {TRABAJOS.map((t) => (
                        <button key={t.id} id={`trabajo-${t.id}`} onClick={() => irA(t.id)}
                                className="w-full flex items-center gap-3 p-2 rounded-xl text-left hover:bg-surface-muted">
                            <span className="grid place-items-center w-9 h-9 rounded-xl bg-sky-50 text-acento">
                                <span className="material-symbols-outlined text-[20px]">{t.icono}</span>
                            </span>
                            <span className="min-w-0">
                                <span className="flex items-center gap-1.5 text-[13px] font-bold">{t.titulo}<Experimental id={t.id} /></span>
                                <span className="block text-[11.5px] text-muted">{t.detalle}</span>
                            </span>
                        </button>
                    ))}
                    <div className="my-1 h-px bg-line" />
                    <button id="trabajo-manual" onClick={() => irA('manual')}
                            className="w-full flex items-center gap-3 p-2 rounded-xl text-left hover:bg-surface-muted">
                        <span className="grid place-items-center w-9 h-9 rounded-xl bg-amber-50 text-aviso">
                            <span className="material-symbols-outlined text-[20px]">menu_book</span>
                        </span>
                        <span className="min-w-0">
                            <span className="block text-[13px] font-bold">Introducción a la odontología digital</span>
                            <span className="block text-[11.5px] text-muted">El manual: escaneo, diseño, materiales y fabricación</span>
                        </span>
                    </button>
                </div>,
                abierto.en,
            )}
        </span>
    );
};
