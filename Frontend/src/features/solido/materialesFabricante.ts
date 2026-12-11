/**
 * Espesor mínimo y sección de conector de cada material, tal cual los da su fabricante en las instrucciones de uso.
 * Cada número lleva el documento, su revisión y la página de donde sale. Lo que el documento no da —espaciador,
 * espacio en el margen, rampa, fresa— NO está acá: lo declara el profesional con su propia fuente.
 *
 * Sólo materiales monolíticos: la cáscara arma la pieza a contorno completo. Los de estructura para recubrir
 * (zirconia LT/MO, CoCr sinterizado) dan el espesor de la cofia, no el de una corona anatómica, y no se cargan.
 *
 * Algunos PDF oficiales se leyeron de copias en sitios de distribuidores (el portal del fabricante no los sirve
 * sin navegador): el documento es el del fabricante, con su número y revisión. Ver docs/general-deuda.md.
 * Leídos el 09/12/2026.
 */

/** Un mínimo con su procedencia. `mm` rige en las paredes; `incremento_oclusal_mm` se suma en el tercio oclusal o incisal
 *  cuando el fabricante pide más ahí (la estructura de los CAD de laboratorio: mínimo general + incremento oclusal). */
export interface MinimoFabricante { mm: number; incremento_oclusal_mm?: number; fuente: string; nota?: string }
export interface ConectorFabricante { mm2: number; fuente: string; nota?: string; desde4?: { mm2: number; nota: string } }
/** Hasta dónde llega un puente según el fabricante. Lo que el documento no dice queda sin poner: el Motor no lo inventa
 *  (`Motor/unidades.py`). `pilar_terminal_hasta`: la última pieza (1 a 8) que puede ser pilar. */
export interface LimitesPuente {
    max_unidades?: number; max_ponticos_seguidos?: number; voladizo_ponticos?: number; pilar_terminal_hasta?: number;
    fuente: string;
}

export interface MaterialFabricante {
    nombre: string;
    /** Corona por zona (anterior: piezas 1 a 3; posterior: 4 a 8). `null`: el documento no la indica. */
    corona: { anterior: MinimoFabricante; posterior: MinimoFabricante } | null;
    carilla: MinimoFabricante | null;
    /** Puente de 3 piezas (`desde4`: con 4 o más). `null`: el documento no indica puentes. */
    conector: { anterior: ConectorFabricante; posterior: ConectorFabricante } | null;
    /** `null`: el documento no indica puentes. */
    puente: LimitesPuente | null;
}

const EMAX_CAD = 'Ivoclar, IPS e.max CAD, instrucciones de uso 740210/WW Rev. 4 (2022-04-11), tabla de espesores mínimos (pulido y maquillaje), p. 5-6';
const EMAX_CAD_LAB = 'Ivoclar, IPS e.max CAD Monolithic Solutions Labside, Rev. 0 (2017-02), p. 17';
const ZIRCAD = 'Ivoclar, IPS e.max ZirCAD Labside, instrucciones de uso 747728/WW Rev. 1 (2023-10-09), p. 4';
const EMAX_CAD_IND = 'Ivoclar, IPS e.max CAD, instrucciones de uso 740210/WW Rev. 4 (2022-04-11), indicaciones y limitaciones, p. 2';
const ZIRCAD_IND = 'Ivoclar, IPS e.max ZirCAD Labside, instrucciones de uso 747728/WW Rev. 1 (2023-10-09), indicaciones p. 2, puentes en voladizo p. 4';
const TELIO_IND = 'Ivoclar, Telio CAD Monolithic Solutions, mode d\'emploi Rev. 0 (2017-01-25), contre-indications, p. 5';
const TELIO = 'Ivoclar, Telio CAD Monolithic Solutions, mode d\'emploi Rev. 0 (2017-01-25), p. 9';
const PCR = 'Formlabs, Permanent Crown Resin, instrucciones de uso PRNT-106964 Rev 06 (2025-01-14), p. 3-5';

export const MATERIALES_FABRICANTE: readonly MaterialFabricante[] = [
    {
        nombre: 'Disilicato de litio — IPS e.max CAD (pulido o maquillaje)',
        corona: {
            anterior: { mm: 1.2, incremento_oclusal_mm: 0.3, fuente: EMAX_CAD, nota: 'circular 1,2 mm, incisal 1,5' },
            posterior: { mm: 1.5, fuente: EMAX_CAD },
        },
        carilla: { mm: 0.6, incremento_oclusal_mm: 0.1, fuente: EMAX_CAD_LAB, nota: 'circular 0,6 mm, incisal 0,7 (carilla fina: 0,4 circular y 0,5 incisal)' },
        conector: {
            anterior: { mm2: 16, fuente: EMAX_CAD, nota: 'sólo puente de 3 piezas, altura ≥ ancho' },
            posterior: { mm2: 16, fuente: EMAX_CAD, nota: 'sólo puente de 3 piezas hasta el segundo premolar como pilar terminal, altura ≥ ancho' },
        },
        // 3 piezas hasta el segundo premolar como pilar terminal; voladizo y Maryland, no (y el póntico: anterior ≤ 11 mm, premolar ≤ 9)
        puente: { max_unidades: 3, max_ponticos_seguidos: 1, voladizo_ponticos: 0, pilar_terminal_hasta: 5, fuente: EMAX_CAD_IND },
    },
    {
        nombre: 'Zirconia — IPS e.max ZirCAD MT / MT Multi',
        corona: { anterior: { mm: 0.8, fuente: ZIRCAD }, posterior: { mm: 1.0, fuente: ZIRCAD } },
        carilla: null,
        conector: {
            anterior: { mm2: 12, fuente: ZIRCAD, nota: '4 mm de alto × 3 de ancho; máx. 3 piezas y 1 póntico; en MT Multi, en la zona de dentina del disco' },
            posterior: { mm2: 16, fuente: ZIRCAD, nota: 'máx. 3 piezas y 1 póntico; en MT Multi, en la zona de dentina del disco' },
        },
        puente: { max_unidades: 3, max_ponticos_seguidos: 1, voladizo_ponticos: 0, fuente: ZIRCAD_IND },
    },
    {
        nombre: 'Zirconia — IPS e.max ZirCAD Prime (anatómica)',
        corona: { anterior: { mm: 0.8, fuente: ZIRCAD }, posterior: { mm: 1.0, fuente: ZIRCAD } },
        carilla: null,
        conector: {
            anterior: { mm2: 9, fuente: ZIRCAD, nota: 'puente de 3 piezas' },
            posterior: { mm2: 9, fuente: ZIRCAD, nota: 'puente de 3 piezas', desde4: { mm2: 12, nota: 'puente de 4 o más piezas, hasta 2 pónticos' } },
        },
        // hasta 2 pónticos seguidos; voladizo de un póntico con conector de 12 mm². No da un máximo de unidades (en Canadá, 6)
        puente: { max_ponticos_seguidos: 2, voladizo_ponticos: 1, fuente: ZIRCAD_IND },
    },
    {
        nombre: 'PMMA provisional — Telio CAD',
        corona: {
            anterior: { mm: 0.8, incremento_oclusal_mm: 0.7, fuente: TELIO, nota: 'periférico 0,8 mm, oclusal 1,5' },
            posterior: { mm: 0.8, incremento_oclusal_mm: 0.7, fuente: TELIO, nota: 'periférico 0,8 mm, oclusal 1,5' },
        },
        carilla: null,
        conector: {
            anterior: { mm2: 12, fuente: TELIO, nota: 'con 1 o 2 pónticos' },
            posterior: { mm2: 12, fuente: TELIO, nota: 'con 1 póntico; con 2, 16 mm²' },
        },
        // contraindicado con más de dos pónticos conectados; del voladizo no dice nada
        puente: { max_ponticos_seguidos: 2, fuente: TELIO_IND },
    },
    {
        nombre: 'Resina impresa definitiva — Formlabs Permanent Crown',
        corona: { anterior: { mm: 1.0, fuente: PCR }, posterior: { mm: 1.0, fuente: PCR } },
        carilla: { mm: 0.5, fuente: PCR },
        // sólo piezas unitarias: el documento no indica puentes
        conector: null,
        puente: null,
    },
];
