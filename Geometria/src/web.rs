//! LA FACHADA PARA EL NAVEGADOR (código propio del CAD, GPL-3.0 como el resto del crate).
//!
//! Expone al front, por `wasm-bindgen`, las funciones del núcleo de Apex. El front no ve `TriMeshData` ni `glam`: recibe
//! una `Malla` con arreglos planos (posiciones x,y,z, índices de a tres, normales), que es lo que three.js carga directo
//! en un `BufferGeometry` sin copiar vértice por vértice.
//!
//! Un pedido que no se puede cumplir (una pieza que no existe) vuelve como error con el motivo en castellano: el front
//! lo muestra, igual que las negativas del Motor en Python.
use crate::geometry::connector::perforate_implant_screw_channel_watertight;
use crate::geometry::smart_tools::SmartToolsEngine;
use crate::geometry::sculpt::{cortar_disco, normal_media, recortar_contra, siguen_cerca, subdividir_en_bola, abrasion, abrasion_incisal, frenar_espesor, pesos_fijos, pesos_tirar_con, puntos_para_fijar, respetar_fijos, CrownSculptor, MorphSession, PointSpatialGrid, SculptMode, SculptStrokeCache};
use wasm_bindgen::prelude::*;

use crate::core::library_manager::{ToothLibraryManager, ALL_FDI_TEETH};
use crate::core::case_manager::DesignParameters;
use crate::geometry::crown::CrownDesigner;
use crate::geometry::margin::MarginLineController;
use crate::geometry::mesh::{build_orthonormal_basis, MeshCollider, TriMeshData};
use glam::{Mat4, Quat, Vec3, Vec4};

#[wasm_bindgen]
extern "C" {
    #[wasm_bindgen(js_namespace = console)]
    fn error(s: &str);
}

/// Un `panic!` de Rust llega al navegador como «unreachable», sin el motivo: éste lo escribe en la consola antes.
#[wasm_bindgen(start)]
pub fn arrancar() {
    std::panic::set_hook(Box::new(|info| error(&format!("Geometria (Rust): {info}"))));
}

/// Una malla lista para three.js, en milímetros.
#[wasm_bindgen]
pub struct Malla {
    posiciones: Vec<f32>,
    indices: Vec<u32>,
    normales: Vec<f32>,
}

#[wasm_bindgen]
impl Malla {
    #[wasm_bindgen(getter)]
    pub fn posiciones(&self) -> Vec<f32> {
        self.posiciones.clone()
    }
    #[wasm_bindgen(getter)]
    pub fn indices(&self) -> Vec<u32> {
        self.indices.clone()
    }
    #[wasm_bindgen(getter)]
    pub fn normales(&self) -> Vec<f32> {
        self.normales.clone()
    }
    #[wasm_bindgen(getter)]
    pub fn vertices(&self) -> usize {
        self.posiciones.len() / 3
    }
    #[wasm_bindgen(getter)]
    pub fn triangulos(&self) -> usize {
        self.indices.len() / 3
    }
}

fn a_malla(m: &TriMeshData) -> Malla {
    let mut m = m.clone();
    if m.normals.len() != m.positions.len() {
        m.compute_normals();
    }
    Malla {
        posiciones: m.positions.iter().flat_map(|v| [v.x, v.y, v.z]).collect(),
        indices: m.indices.iter().flat_map(|t| *t).collect(),
        normales: m.normals.iter().flat_map(|v| [v.x, v.y, v.z]).collect(),
    }
}

/// La versión del núcleo (para saber qué Apex corre en el navegador).
#[wasm_bindgen]
pub fn version() -> String {
    format!("dentalcore-cad-geometria {} (núcleo de Apex DentalCraft)", env!("CARGO_PKG_VERSION"))
}

/// Las 32 piezas FDI que la biblioteca generada por código sabe hacer.
/// Los 7 materiales de Apex (`APEX_MATERIAL_PRESETS`), en JSON, como BORRADOR: Apex no dice de dónde salen sus cotas,
/// así que vuelven sin `fuente` y la cáscara se sigue negando hasta que el profesional la declare (IFU del fabricante o
/// literatura). Se cargan para no tipearlas, no para creerles.
#[wasm_bindgen]
pub fn materiales_apex() -> String {
    use crate::core::case_manager::APEX_MATERIAL_PRESETS;
    let v: Vec<serde_json::Value> = APEX_MATERIAL_PRESETS.iter().map(|p| serde_json::json!({
        "nombre": p.name, "espaciador_mm": p.cement_gap_mm, "margen_mm": p.marginal_gap_mm, "rampa_mm": p.margin_ramp_width_mm,
        "espesor_mm": p.min_thickness_mm, "espesor_carilla_mm": p.min_thickness_veneer_mm,
        "fresa_mm": if p.drill_compensation_enabled { p.drill_radius_mm } else { 0.0 },
        "conector_mm2": p.connector_area_mm2, "descripcion": p.description, "fuente": "",
    })).collect();
    serde_json::Value::Array(v).to_string()
}

#[wasm_bindgen]
pub fn piezas_biblioteca() -> Vec<i32> {
    ALL_FDI_TEETH.to_vec()
}

/// La corona anatómica de biblioteca de una pieza FDI (11–48), generada por código, en mm.
#[wasm_bindgen]
pub fn diente_biblioteca(fdi: i32) -> Result<Malla, JsError> {
    if !ALL_FDI_TEETH.contains(&fdi) {
        return Err(JsError::new(&format!("La pieza {fdi} no es una pieza permanente FDI (11 a 48).")));
    }
    let m = ToothLibraryManager::generate_procedural_tooth_crown(fdi);
    if m.is_empty() {
        return Err(JsError::new(&format!("La biblioteca no generó la pieza {fdi}.")));
    }
    Ok(a_malla(&m))
}

// ═══ EL MARGEN (fase 1 de docs/general-apex.md) ═══
//
// Medido el 05/12 sobre el banco de 98 preparaciones (`Geometria/examples/margen_banco.rs` +
// `Motor/medir_margen_apex.py`), con 8 clics tomados del margen verdadero, sobre el muñón: la curva de Apex (spline
// Catmull-Rom cerrada proyectada a la superficie) da 89 µm de error medio y 463 µm de máximo (medianas), contra 213 y
// 684 µm de nuestra geodésica. El imán no cambia el número en el banco (sus márgenes son el borde gingival de un muñón
// virtual, sin hombro tallado). La detección automática erra ~0,7 mm en el banco: se ofrece como PROPUESTA a corregir.

/// Lee un STL (binario o ASCII) desde sus bytes, como `TriMeshData::load_stl` de Apex: mismo lector, mismo soldado.
fn stl_desde_bytes(bytes: &[u8]) -> Result<TriMeshData, JsError> {
    let indexed = stl_io::read_stl(&mut std::io::Cursor::new(bytes))
        .map_err(|e| JsError::new(&format!("No se pudo leer el STL: {e}")))?;
    let positions: Vec<Vec3> = indexed.vertices.iter().map(|v| Vec3::new(v[0], v[1], v[2])).collect();
    let indices: Vec<[u32; 3]> = indexed.faces.iter().map(|f| [f.vertices[0] as u32, f.vertices[1] as u32, f.vertices[2] as u32]).collect();
    let m = TriMeshData::new(positions, indices).weld_vertices_preserve_watertight(1e-5);
    if m.is_empty() {
        return Err(JsError::new("El STL no tiene triángulos."));
    }
    Ok(m)
}

fn plano(v: &[Vec3]) -> Vec<f32> {
    v.iter().flat_map(|p| [p.x, p.y, p.z]).collect()
}

/// El margen sobre una malla (la preparación, en el marco de la pieza: Z = eje de inserción).
#[wasm_bindgen]
pub struct ControladorMargen {
    c: MarginLineController,
    malla: TriMeshData,
}

#[wasm_bindgen]
impl ControladorMargen {
    /// `marco`: la matriz mundo→pieza, 16 números por filas (la de `caso.marco_pieza` / `verdad.json`). Sin ella, la
    /// malla queda como viene y el eje de inserción se toma como +Z.
    #[wasm_bindgen(constructor)]
    pub fn new(stl: &[u8], marco: Option<Vec<f32>>) -> Result<ControladorMargen, JsError> {
        let mut m = stl_desde_bytes(stl)?;
        if let Some(f) = marco {
            if f.len() != 16 {
                return Err(JsError::new("El marco de la pieza tiene que tener 16 números (4×4 por filas)."));
            }
            let mm = Mat4::from_cols_array(&[f[0], f[4], f[8], f[12], f[1], f[5], f[9], f[13], f[2], f[6], f[10], f[14], f[3], f[7], f[11], f[15]]);
            for p in m.positions.iter_mut() {
                *p = (mm * Vec4::new(p.x, p.y, p.z, 1.0)).truncate();
            }
        }
        m.compute_normals();
        let mut c = MarginLineController::default();
        c.set_target_mesh(m.clone());
        Ok(ControladorMargen { c, malla: m })
    }

    /// La malla soldada, en el marco en que se trabaja: para dibujarla.
    pub fn malla(&self) -> Malla {
        a_malla(&self.malla)
    }

    /// Agrega un nodo donde se hizo clic. `insertar`: en el tramo más cercano (si no, al final). Devuelve su índice.
    pub fn agregar(&mut self, x: f32, y: f32, z: f32, iman: bool, insertar: bool) -> usize {
        self.c.add_control_point(Vec3::new(x, y, z), iman, insertar)
    }

    pub fn mover(&mut self, i: usize, x: f32, y: f32, z: f32, iman: bool) {
        self.c.move_control_point(i, Vec3::new(x, y, z), iman);
    }

    pub fn borrar(&mut self, i: usize) {
        self.c.remove_control_point(Some(i));
    }

    /// El nodo más cercano a un punto, a menos de `max_mm`; -1 si no hay.
    pub fn cercano(&self, x: f32, y: f32, z: f32, max_mm: f32) -> i32 {
        self.c.find_nearest_control_point(Vec3::new(x, y, z), max_mm).map_or(-1, |i| i as i32)
    }

    pub fn limpiar(&mut self) {
        self.c.clear();
    }

    /// La propuesta automática de Apex (16 nodos editables), con la semilla sobre el CENTRO del muñón y no en su
    /// vértice más alto: en un molar ese vértice es una cúspide y los perfiles radiales salen corridos (en el banco,
    /// el error máximo baja de 4,1 a 1,6 mm). Es una propuesta: hay que revisarla nodo por nodo.
    pub fn proponer(&mut self) {
        let n = self.malla.positions.len().max(1) as f32;
        let cxy = self.malla.positions.iter().fold(Vec3::ZERO, |s, p| s + Vec3::new(p.x, p.y, 0.0)) / n;
        let zmax = self.malla.positions.iter().map(|p| p.z).fold(f32::MIN, f32::max);
        let semilla = self.c.project_to_surface(Vec3::new(cxy.x, cxy.y, zmax + 1.0));
        self.c.clear();
        self.c.auto_detect_margin_from_stump_top(semilla, Vec3::Z, 16, 6.2);
    }

    /// Los nodos (x, y, z planos).
    pub fn nodos(&self) -> Vec<f32> {
        plano(&self.c.control_points)
    }

    /// La curva cerrada sobre la superficie (180 puntos con 3 nodos o más).
    pub fn curva(&self) -> Vec<f32> {
        plano(&self.c.curve_points)
    }
}

// ═══ EL SÓLIDO (fase 2 de docs/general-apex.md) ═══
//
// La cáscara de Apex (`generate_crown_from_positioned_tooth`) sobre NUESTRA corona colocada y adaptada (paso «Corona»
// del Motor): intradós con espacio de cemento, cierre en el margen, compensación de fresa opcional y la auditoría de
// cobertura del muñón (se niega si el muñón queda expuesto). Medido en el banco: el cemento real sale ~40 µm por encima
// del declarado, así que el número que se muestra lo mide el Motor (`medir_solido`), no éste.

/// El sólido de la corona y la auditoría de Apex.
#[wasm_bindgen]
pub struct Solido {
    malla: TriMeshData,
    espesor_min: f32,
    rampa: f32,
    curva: Vec<Vec3>,
    eje_insercion: Vec3,
    valida: bool,
    expuestos: usize,
    penetracion_mm: f32,
    eje_corregido: bool,
    eje: Vec<f32>,
    aviso: String,
    /// El que propone `carilla::eje_propuesto` (vacío en la corona).
    eje_propuesto: Vec<f32>,
}

#[wasm_bindgen]
impl Solido {
    #[wasm_bindgen(getter)] pub fn posiciones(&self) -> Vec<f32> { plano(&self.malla.positions) }
    #[wasm_bindgen(getter)] pub fn indices(&self) -> Vec<u32> { self.malla.indices.iter().flat_map(|t| *t).collect() }
    /// 1 si el vértice es de la superficie externa, 0 si es del intradós: con eso el Motor mide el espesor.
    #[wasm_bindgen(getter)] pub fn externos(&self) -> Vec<u8> { self.malla.is_external.iter().map(|&e| e as u8).collect() }
    #[wasm_bindgen(getter)] pub fn valida(&self) -> bool { self.valida }
    #[wasm_bindgen(getter)] pub fn expuestos(&self) -> usize { self.expuestos }
    #[wasm_bindgen(getter)] pub fn penetracion_mm(&self) -> f32 { self.penetracion_mm }
    #[wasm_bindgen(getter)] pub fn eje_corregido(&self) -> bool { self.eje_corregido }
    #[wasm_bindgen(getter)] pub fn eje(&self) -> Vec<f32> { self.eje.clone() }
    #[wasm_bindgen(getter)] pub fn aviso(&self) -> String { self.aviso.clone() }
    #[wasm_bindgen(getter)] pub fn eje_propuesto(&self) -> Vec<f32> { self.eje_propuesto.clone() }

    fn con(&self, malla: TriMeshData) -> Solido {
        Solido { malla, curva: self.curva.clone(), eje: self.eje.clone(), aviso: self.aviso.clone(), eje_propuesto: self.eje_propuesto.clone(), ..*self }
    }

    /// La misma cáscara con los vértices corridos (mismo orden, misma topología, mismo intradós marcado): lo que
    /// devuelve un ajuste del Motor (`contacto_pilares`). Se niega si cambió la cantidad de vértices o si se movió un
    /// vértice del intradós: el cemento que midió «Sólido» es el de ese intradós.
    pub fn con_posiciones(&self, posiciones: &[f32]) -> Result<Solido, JsError> {
        let n = self.malla.positions.len();
        if posiciones.len() != 3 * n || posiciones.iter().any(|v| !v.is_finite()) {
            return Err(JsError::new(&format!("Llegaron {} números para {n} vértices (o alguno inválido).", posiciones.len())));
        }
        let mut m = self.malla.clone();
        let ext = &self.malla.is_external;
        for (i, p) in m.positions.iter_mut().enumerate() {
            let q = Vec3::new(posiciones[3 * i], posiciones[3 * i + 1], posiciones[3 * i + 2]);
            if ext.len() == n && !ext[i] && q.distance(*p) > 1e-6 {
                return Err(JsError::new("El ajuste movió el intradós: el cemento medido ya no valdría. No se acepta."));
            }
            *p = q;
        }
        m.compute_normals();
        Ok(self.con(m))
    }

    /// CORONA SOBRE IMPLANTE: la chimenea del tornillo (`perforate_implant_screw_channel_watertight`, Apex v0.6.6) por
    /// el eje del implante (`origen` en la plataforma, `eje` hacia oclusal). El diámetro es del fabricante del implante
    /// (el del destornillador y la cabeza del tornillo): va con su `fuente`. Lo mide el Motor (`canal_tornillo`).
    pub fn chimenea(&self, ox: f32, oy: f32, oz: f32, dx: f32, dy: f32, dz: f32, diametro_mm: f32, fuente: String) -> Result<Solido, JsError> {
        let f = fuente.trim().to_lowercase();
        if f.is_empty() || f.contains("supuest") {
            return Err(JsError::new("Sin fuente no se abre el canal: el diámetro es el del sistema del implante (su fabricante)."));
        }
        // el rango en que la chimenea trabaja (recorta el radio a 0,45–3 mm): afuera se niega en vez de recortar
        if !(0.9..=6.0).contains(&diametro_mm) { return Err(JsError::new(&format!("Canal de {diametro_mm} mm: fuera de rango (0,9 a 6 mm)."))); }
        let eje = Vec3::new(dx, dy, dz);
        if eje.length_squared() < 1e-12 { return Err(JsError::new("El eje del canal es nulo.")); }
        let m = perforate_implant_screw_channel_watertight(&self.malla, Vec3::new(ox, oy, oz), eje.normalize(), diametro_mm / 2.0);
        Ok(self.con(m))
    }

    /// Suavizado anatómico (`smart_anatomical_smooth`: Taubin, sin perder volumen; no toca el intradós ni baja del
    /// espesor mínimo del material). Geométrico: no trae cotas clínicas. 1 a 10 vueltas.
    pub fn suavizar(&self, vueltas: u32) -> Result<Solido, JsError> {
        if !(1..=10).contains(&vueltas) { return Err(JsError::new(&format!("{vueltas} vueltas de suavizado: entre 1 y 10."))); }
        Ok(self.con(SmartToolsEngine::smart_anatomical_smooth(&self.malla, vueltas as usize, self.espesor_min)))
    }

    /// Perfil de emergencia (`smart_emergence_profile`): ensancha (o adelgaza, si es negativo) la franja de 0,25 a
    /// 2,6 mm sobre el margen. Cuánto es una decisión clínica: va con su `fuente`, como las cotas del material.
    pub fn emergencia(&self, convexidad_mm: f32, fuente: String) -> Result<Solido, JsError> {
        let f = fuente.trim().to_lowercase();
        if f.is_empty() || f.contains("supuest") {
            return Err(JsError::new("Sin fuente no se cambia el perfil de emergencia: cuánto se abomba junto a la encía lo decide el profesional o un protocolo escrito."));
        }
        if !(-0.5..=0.5).contains(&convexidad_mm) { return Err(JsError::new(&format!("Convexidad de {convexidad_mm} mm: fuera de rango (−0,5 a 0,5 mm)."))); }
        // la emergencia de Apex abomba radialmente desde el centro de UNA curva y mide la altura desde lo más bajo de la
        // pieza: sobre el puente unido (`para_esculpir` junta los márgenes de los pilares en una sola lista, con un salto
        // de un pilar al otro) el centro cae en el póntico y lo más bajo es su base. Se aplica a cada pilar antes de unir
        if self.curva.windows(2).any(|w| w[0].distance(w[1]) > 3.0) {
            return Err(JsError::new("Esta pieza tiene más de un margen (un puente unido): el perfil de emergencia se aplica a cada pilar antes de armar el puente."));
        }
        Ok(self.con(SmartToolsEngine::smart_emergence_profile(&self.malla, &self.curva, self.eje_insercion, convexidad_mm, self.espesor_min)))
    }

    /// Refuerzo del espesor mínimo (`smart_enforce_min_thickness`): empuja hacia afuera lo externo que quedó por debajo
    /// del mínimo del material (después de suavizar o de tocar la emergencia). El intradós no se mueve.
    ///
    /// Apex mide el espesor contra los VÉRTICES del intradós (la superficie entre ellos queda más cerca: en 011_16 dejaba
    /// 11 µm de menos, 05/12) y no empuja lo que está pegado al intradós (su rampa vale ~0 por debajo de 0,08 mm, para no
    /// abrir el borde del margen). Lo que queda debajo del mínimo después de su pasada se corrige ACÁ, vértice por
    /// vértice, contra la superficie exacta: lejos del margen (a más de rampa + 0,5 mm de la curva, como lo mide el
    /// Motor) cada vértice delgado sale en la dirección intradós→vértice hasta el mínimo, y sus vecinos acompañan a
    /// medias para no dejar una púa. Antes se subía el objetivo GLOBAL lo que faltara en el peor punto: un punto pegado
    /// al intradós, que Apex no movía, lo llevaba de 0,6 a ~1,6 mm y engordaba toda la corona; en el puente 013 (pilar
    /// 14) eso la metía 268 µm en el antagonista (05/12).
    ///
    /// `incremento_oclusal_mm`: lo que el fabricante pide de más en el tercio oclusal o incisal (e.max CAD anterior:
    /// 1,5 incisal sobre 1,2 circular). El tercio es el mismo corte que `medir_solido` en el Motor: por encima de 2/3
    /// de la altura de la pieza sobre el centro del margen, a lo largo del eje de inserción. 0 = un solo mínimo.
    pub fn reforzar_espesor(&self, incremento_oclusal_mm: f32) -> Solido {
        self.reforzar(incremento_oclusal_mm, None)
    }

    /// La CARILLA por zona: el tercio incisal se corta por el EJE LARGO del diente (el que devolvió `medir_solido` en
    /// `espesor.eje_largo`), desde lo más cervical del margen hasta lo más incisal de la cáscara: el mismo corte con el
    /// que el Motor mide. Por el eje de inserción (vestibular) la carilla no tiene tercios.
    pub fn reforzar_espesor_eje(&self, incremento_incisal_mm: f32, x: f32, y: f32, z: f32) -> Solido {
        let e = Vec3::new(x, y, z);
        if e.length() < 1e-6 { return self.reforzar(0.0, None) }
        self.reforzar(incremento_incisal_mm, Some(e.normalize()))
    }
}

impl Solido {
    fn reforzar(&self, incremento_oclusal_mm: f32, eje: Option<Vec3>) -> Solido {
        let n = self.malla.positions.len();
        let ext = &self.malla.is_external;
        let caras: Vec<[u32; 3]> = self.malla.indices.iter().copied()
            .filter(|t| ext.len() == n && t.iter().all(|&i| !ext[i as usize])).collect();
        let intrados = MeshCollider::from_mesh(&TriMeshData::new(self.malla.positions.clone(), caras));
        let margen = PointSpatialGrid::from_points(&self.curva, 0.65);
        // 0,05 menos que el corte del Motor: él mide la distancia a los vértices del BORDE del intradós y acá se mide a
        // los puntos de la curva; muestreados distinto, un vértice a 1,50x mm quedaba afuera de acá y adentro de la medida
        // (012, puente unido, 11/12: 1 punto a 349 µm, 1,50 mm del margen del 16, el único bajo el mínimo)
        let lejos = self.rampa + 0.5 - 0.05;
        let mut m = SmartToolsEngine::smart_enforce_min_thickness(&self.malla, self.espesor_min);
        let Some(col) = &intrados else { return self.con(m) };
        if m.is_external.len() != n { return self.con(m) }
        let adj = m.build_adjacency();
        let inc = incremento_oclusal_mm.max(0.0);
        // el tercio se vuelve a decidir en cada pasada con las posiciones de ESE momento (`objetivo_por_zona`): decidido
        // una vez al principio, un vértice de la pared justo debajo del corte salía empujado hacia arriba, cruzaba el
        // corte y el Motor lo medía como oclusal (013 pilar 14 con +0,5: 11 puntos a 667–1008 µm contra 1100, todos a
        // 0,01–0,10 mm por encima del corte; 10/12)
        // El empuje sale en la dirección intradós→vértice: en una fosa oclusal esas direcciones se cruzan y el empuje
        // pliega la superficie (013, pilar 14: de 95 a 602 µm dejaba 23 rendijas, todas en el tercio oclusal, y 0 sin
        // reforzar; 08/12). Después de cada empuje se relajan las plegadas (`relax_folded_seams`, el intradós fijo) y se
        // vuelve a empujar lo que la relajación haya adelgazado. Medido: 013 pilar 14 23 → 0; 012_14 (de 0 µm a 602)
        // 114 → 22; donde no plegaba (011_16, 013_14, 012_16, 013 pilar 16) queda idéntico. Promediar la dirección con
        // el primer anillo lo empeoró (012 pilar 14: 26 rendijas y 469 µm): no va.
        for _ in 0..6 {
            self.empujar_espesor(&mut m, col, &margen, &adj, inc, lejos, eje);
            if crate::geometry::connector::contar_plegadas(&m) == 0 { break }
            crate::geometry::connector::relax_folded_seams(&mut m, 32);
            m.compute_normals();
        }
        // el espesor manda: si la última tanda fue relajar, lo que adelgazó se vuelve a empujar (y si eso pliega, lo
        // dice `medir_solido`)
        self.empujar_espesor(&mut m, col, &margen, &adj, inc, lejos, eje);
        self.con(m)
    }

    /// El espesor que pide cada vértice: el mínimo, y `inc` más en el tercio oclusal o incisal (por encima de 2/3 de
    /// la altura de la pieza sobre el centro del margen, a lo largo del eje de inserción: el corte de `medir_solido`).
    /// Con `eje` (la carilla), por el eje largo desde lo más cervical del margen, como `medir_solido`.
    fn objetivo_por_zona(&self, m: &TriMeshData, inc: f32, eje: Option<Vec3>) -> Vec<f32> {
        let c = self.curva.iter().copied().fold(Vec3::ZERO, |a, p| a + p) / self.curva.len().max(1) as f32;
        let e = eje.unwrap_or(self.eje_insercion);
        let alto = |p: Vec3| (p - c).dot(e);
        let z0 = if eje.is_some() { self.curva.iter().map(|&p| alto(p)).fold(f32::MAX, f32::min) } else { 0.0 };
        let z1 = m.positions.iter().map(|&p| alto(p)).fold(f32::MIN, f32::max);
        let corte = z0 + 2.0 * (z1 - z0) / 3.0;
        m.positions.iter().map(|&p| self.espesor_min + 0.002 + if inc > 0.0 && alto(p) > corte { inc } else { 0.0 }).collect()
    }

    /// Una tanda del empuje de `reforzar_espesor` (hasta 4 pasadas): cada vértice externo lejos del margen que quedó
    /// por debajo del objetivo sale hasta él; sus vecinos acompañan a medias.
    fn empujar_espesor(&self, m: &mut TriMeshData, col: &MeshCollider, margen: &PointSpatialGrid, adj: &[Vec<usize>],
                       inc: f32, lejos: f32, eje: Option<Vec3>) {
        let n = m.positions.len();
        for _ in 0..4 {
            let objetivo = self.objetivo_por_zona(m, inc, eje);
            let mut falta = vec![0.0_f32; n];
            let mut dir = vec![Vec3::ZERO; n];
            for i in 0..n {
                let p = m.positions[i];
                if !m.is_external[i] || margen.nearest(p).0 <= lejos { continue }
                let q = col.project_point(p);
                let d = p.distance(q);
                dir[i] = if d > 1e-5 { (p - q) / d } else { m.normals[i] };
                falta[i] = (objetivo[i] - d).max(0.0);
            }
            if falta.iter().all(|&f| f <= 0.0) { break }
            let propia = falta.clone();
            for i in 0..n {
                if propia[i] > 0.0 || dir[i] == Vec3::ZERO || adj[i].is_empty() { continue }
                let vecina = adj[i].iter().map(|&j| propia[j]).fold(0.0_f32, f32::max);
                falta[i] = 0.5 * vecina;
            }
            for i in 0..n {
                if falta[i] > 0.0 { m.positions[i] += dir[i] * falta[i]; }
            }
            m.compute_normals();
        }
    }
}

/// EL ESCULPIDO (fase 4 de docs/general-apex.md): el pincel y el morph de Apex (`CrownSculptor`) sobre una copia de la
/// cáscara. Trabaja EN EL LUGAR (un trazo son decenas de toques por segundo) y guarda cada trazo para deshacerlo. Ni el
/// pincel ni el morph mueven el intradós ni bajan del espesor mínimo del material de la cáscara. Radio y fuerza son de
/// la herramienta, no cotas clínicas. `terminar` devuelve un `Solido` nuevo, que se vuelve a medir entero en el Motor.
#[wasm_bindgen]
pub struct Esculpidor {
    s: Solido,
    cache: SculptStrokeCache,
    morph: Option<MorphSession>,
    /// Cada trazo guarda la malla entera (subdividir cambia la cantidad de vértices).
    historia: Vec<TriMeshData>,
    /// La cáscara al empezar a mover/girar/escalar: cada `transformar` parte de acá, no se acumula.
    base_transformacion: Option<TriMeshData>,
    /// Lo mismo para el modelado por zonas (`zonas`): cúspides, fosa y ecuador son valores absolutos desde acá.
    base_zonas: Option<TriMeshData>,
    /// Lo deshecho, para rehacerlo; un trazo nuevo lo vacía.
    rehechos: Vec<TriMeshData>,
    /// Lo que se pidió dejar fijo (cúspides, ecuador), para volver a calcularlo si cambia la malla.
    fijar_pedido: (bool, bool),
    /// La arcada (los vecinos) y el antagonista alrededor de la pieza, para recortar contra ellos.
    /// DISCO DE CORTE: la cáscara al colocarlo (cortes absolutos desde acá), el punto y la normal del clic.
    base_disco: Option<(TriMeshData, Vec3, Vec3)>,
    vecinos: Option<MeshCollider>,
    antagonista: Option<MeshCollider>,
    /// PINTAR Y TIRAR: lo pintado como «se mueve» y como «quieto», el ancho de la banda elástica, los pesos que salen de
    /// ahí y la cáscara al tomar (tirar es absoluto desde ahí).
    movil: Vec<bool>,
    quieto: Vec<bool>,
    elastico: Vec<bool>,
    banda_mm: f32,
    pesos_tirar: Vec<f32>,
    base_tirar: Option<TriMeshData>,
    /// La cáscara al empezar la abrasión (valores absolutos desde acá) y sus puntas de cúspide.
    base_abrasion: Option<(TriMeshData, Vec<Vec3>)>,
    /// Cuánto queda fijo cada vértice (0 libre, 1 fijo): las puntas de las cúspides y el ecuador, si se pidieron.
    fijo: Vec<f32>,
    /// La cáscara al tomar con el morph (el morph arrastra desde ahí), para devolver lo fijo a su lugar.
    base_morph: Option<Vec<Vec3>>,
}

impl Esculpidor {
    /// Si la malla cambió de vértices (subdividir, o deshacer/rehacer a través de eso): el pincel se prepara de nuevo, lo
    /// pintado para tirar se borra y lo fijo se vuelve a calcular.
    fn si_cambio_la_malla(&mut self, n_antes: usize) {
        if self.s.malla.positions.len() == n_antes { return; }
        self.cache = CrownSculptor::prepare_sculpt_cache(&self.s.malla);
        self.movil.clear(); self.quieto.clear(); self.elastico.clear(); self.pesos_tirar.clear();
        self.morph = None; self.base_morph = None;
        self.base_transformacion = None; self.base_zonas = None; self.base_tirar = None; self.base_abrasion = None; self.base_disco = None;
        if !self.fijo.is_empty() { let (c, e) = self.fijar_pedido; self.fijar(c, e); }
    }

    /// Lo fijo vuelve a donde estaba en `antes`, en la medida de su peso.
    fn respetar_fijo(&mut self, antes: &[Vec3]) {
        if respetar_fijos(&mut self.s.malla.positions, antes, &self.fijo) { self.s.malla.compute_normals(); }
    }
}

#[wasm_bindgen]
impl Esculpidor {
    #[wasm_bindgen(constructor)]
    pub fn new(s: &Solido) -> Esculpidor {
        let s = s.con(s.malla.clone());
        let cache = CrownSculptor::prepare_sculpt_cache(&s.malla);
        Esculpidor { s, cache, morph: None, historia: Vec::new(), base_transformacion: None, base_zonas: None,
                     rehechos: Vec::new(), fijar_pedido: (false, false), vecinos: None, antagonista: None, base_disco: None, fijo: Vec::new(), base_morph: None,
                     movil: Vec::new(), quieto: Vec::new(), elastico: Vec::new(), banda_mm: 1.5, pesos_tirar: Vec::new(), base_tirar: None, base_abrasion: None }
    }

    #[wasm_bindgen(getter)] pub fn posiciones(&self) -> Vec<f32> { plano(&self.s.malla.positions) }
    #[wasm_bindgen(getter)] pub fn indices(&self) -> Vec<u32> { self.s.malla.indices.iter().flat_map(|t| *t).collect() }
    #[wasm_bindgen(getter)] pub fn trazos(&self) -> usize { self.historia.len() }

    /// Marca el comienzo de un trazo (un arrastre del mouse): es la unidad que deshace `deshacer`.
    pub fn empezar_trazo(&mut self) {
        self.historia.push(self.s.malla.clone());
        if self.historia.len() > 40 { self.historia.remove(0); }
        self.rehechos.clear();
    }

    /// Un toque del pincel en (x, y, z). `modo`: 0 agregar, 1 quitar, 2 suavizar, 3 aplanar, 4 rellenar (una muesca o
    /// un hueco, hasta el plano del borde sano que la rodea), 5 punta de cuchillo (un surco en V), 6 subdividir (más
    /// triángulos bajo el pincel, sin cambiar la forma; no parte lo que quedaría de menos de 0,1 mm). Radio 0,2–6 mm;
    /// fuerza 0–0,3 mm. Lo fijo (`fijar`) no se mueve.
    pub fn pincel(&mut self, x: f32, y: f32, z: f32, modo: u8, radio_mm: f32, fuerza_mm: f32) -> Result<(), JsError> {
        if !(0.2..=6.0).contains(&radio_mm) || !(0.0..=0.3).contains(&fuerza_mm) {
            return Err(JsError::new("Radio del pincel entre 0,2 y 6 mm; fuerza entre 0 y 0,3 mm por toque."));
        }
        if modo == 6 {
            let n = self.s.malla.positions.len();
            let (m, k) = subdividir_en_bola(&self.s.malla, Vec3::new(x, y, z), radio_mm, 0.1);
            if k > 0 { self.s.malla = m; self.si_cambio_la_malla(n); }
            return Ok(());
        }
        let m = match modo { 0 => SculptMode::Add, 1 => SculptMode::Remove, 2 => SculptMode::Smooth, 3 => SculptMode::Flatten,
            4 => SculptMode::FillCavity, 5 => SculptMode::Knife,
            _ => return Err(JsError::new("Modo de pincel: 0 agregar, 1 quitar, 2 suavizar, 3 aplanar, 4 rellenar, 5 cuchillo, 6 subdividir.")) };
        let antes = if self.fijo.is_empty() { None } else { Some(self.s.malla.positions.clone()) };
        CrownSculptor::apply_brush_stroke_cached(&mut self.s.malla, Vec3::new(x, y, z), m, radio_mm, fuerza_mm, self.s.espesor_min, &self.cache);
        self.s.malla.compute_normals();
        if let Some(a) = antes { self.respetar_fijo(&a); }
        Ok(())
    }

    /// DEJAR FIJO al esculpir: las puntas de las cúspides y/o el ecuador (la línea de mayor contorno respecto del eje de
    /// inserción), en la cáscara como está ahora (`sculpt::puntos_para_fijar`). El pincel y el morph no los mueven (con
    /// un borde suave alrededor). Devuelve los puntos fijos [x, y, z, …] para dibujarlos. Sin nada pedido, suelta todo.
    pub fn fijar(&mut self, cuspides: bool, ecuador: bool) -> Vec<f32> {
        self.fijar_pedido = (cuspides, ecuador);
        if !cuspides && !ecuador { self.fijo.clear(); return Vec::new(); }
        let curva = &self.s.curva;
        let origen = if curva.is_empty() { self.s.malla.center() } else { curva.iter().copied().sum::<Vec3>() / curva.len() as f32 };
        let (puntas, ecu) = puntos_para_fijar(&self.s.malla, origen, self.s.eje_insercion, 1.5, 0.3);
        let n = self.s.malla.positions.len();
        let mut w = vec![0.0f32; n];
        let mut pts = Vec::new();
        if cuspides {
            for (i, x) in pesos_fijos(&self.s.malla, &puntas, 1.0).into_iter().enumerate() { w[i] = w[i].max(x); }
            pts.extend(puntas.iter().copied());
        }
        if ecuador {
            for (i, x) in pesos_fijos(&self.s.malla, &ecu, 0.6).into_iter().enumerate() { w[i] = w[i].max(x); }
            pts.extend(ecu.iter().copied());
        }
        self.fijo = w;
        plano(&pts)
    }

    /// PINTAR para tirar: marca los vértices externos a menos de `radio_mm` de (x, y, z) como `tipo` 1 «se mueve», 0
    /// «quieto», 3 «elástico» (la banda a mano: si hay, reemplaza a la automática) o 2 «borrar», y recalcula los pesos.
    /// Devuelve cuántos vértices se mueven del todo.
    pub fn pintar(&mut self, x: f32, y: f32, z: f32, radio_mm: f32, tipo: u8) -> Result<usize, JsError> {
        if !(0.2..=6.0).contains(&radio_mm) || tipo > 3 { return Err(JsError::new("Pintar: radio 0,2–6 mm; tipo 0 quieto, 1 se mueve, 2 borrar, 3 elástico.")); }
        let n = self.s.malla.positions.len();
        if self.movil.len() != n { self.movil = vec![false; n]; self.quieto = vec![false; n]; self.elastico = vec![false; n]; }
        let c = Vec3::new(x, y, z);
        let ext = self.s.malla.is_external.len() == n;
        for i in 0..n {
            if (ext && !self.s.malla.is_external[i]) || self.s.malla.positions[i].distance(c) > radio_mm { continue; }
            self.movil[i] = tipo == 1;
            self.quieto[i] = tipo == 0;
            self.elastico[i] = tipo == 3;
        }
        self.recalcular_tirar();
        Ok(self.movil.iter().filter(|&&m| m).count())
    }

    /// El ancho de la banda elástica alrededor de lo que se mueve (0–5 mm).
    pub fn banda(&mut self, mm: f32) -> Result<(), JsError> {
        if !(0.0..=5.0).contains(&mm) { return Err(JsError::new("Banda elástica entre 0 y 5 mm.")); }
        self.banda_mm = mm;
        self.recalcular_tirar();
        Ok(())
    }

    /// Borra todo lo pintado.
    pub fn limpiar_pintura(&mut self) { self.movil.clear(); self.quieto.clear(); self.elastico.clear(); self.pesos_tirar.clear(); self.base_tirar = None; }

    /// Cuánto se mueve cada vértice al tirar (0 a 1), para pintarlo; vacío si no hay nada pintado.
    #[wasm_bindgen(getter)] pub fn pesos_tirar(&self) -> Vec<f32> { self.pesos_tirar.clone() }
    /// Lo pintado como quieto (1) o no (0), para pintarlo.
    #[wasm_bindgen(getter)] pub fn pintado_quieto(&self) -> Vec<u8> { self.quieto.iter().map(|&q| q as u8).collect() }
    /// Lo pintado como elástico (1) o no (0).
    #[wasm_bindgen(getter)] pub fn pintado_elastico(&self) -> Vec<u8> { self.elastico.iter().map(|&q| q as u8).collect() }

    /// TIRAR de lo pintado: desplazamiento (dx, dy, dz) en mm desde donde se tomó (absoluto; ±3 mm), cada vértice por su
    /// peso. `normal`: sólo a lo largo de la normal media de lo que se mueve. Nada baja del espesor mínimo (`frenar_espesor`)
    /// y lo fijo (`fijar`) no se mueve. Devuelve cuántos puntos frenó el espesor.
    pub fn tirar(&mut self, dx: f32, dy: f32, dz: f32, normal: bool) -> Result<u32, JsError> {
        if [dx, dy, dz].iter().any(|v| v.abs() > 3.0) { return Err(JsError::new("Tirar hasta ±3 mm por vez.")); }
        if self.pesos_tirar.iter().all(|&w| w <= 0.0) { return Err(JsError::new("Pintá primero lo que se mueve.")); }
        self.base_transformacion = None; self.base_zonas = None;
        if self.base_tirar.is_none() {
            self.empezar_trazo();
            self.base_tirar = Some(self.s.malla.clone());
        }
        let base = self.base_tirar.as_ref().unwrap();
        let mut d = Vec3::new(dx, dy, dz);
        if normal {
            let mut nm = Vec3::ZERO;
            for (i, &w) in self.pesos_tirar.iter().enumerate() { if w >= 1.0 { nm += base.normals[i]; } }
            let nm = nm.normalize_or_zero();
            d = nm * d.dot(nm);
        }
        let mut m = base.clone();
        for (i, &w) in self.pesos_tirar.iter().enumerate() { if w > 0.0 { m.positions[i] += d * w; } }
        let frenados = frenar_espesor(base, &mut m, self.s.espesor_min);
        let antes = base.positions.clone();
        self.s.malla = m;
        if !self.fijo.is_empty() { respetar_fijos(&mut self.s.malla.positions, &antes, &self.fijo); }
        self.s.malla.compute_normals();
        Ok(frenados)
    }

    /// ABRASIÓN: aplana las puntas de las cúspides `mm` (0–1,5) en facetas de 2,5 mm de radio (`sculpt::abrasion`), o con
    /// `incisal` todo el borde incisal en una faceta (`sculpt::abrasion_incisal`, para los anteriores), sin bajar del
    /// espesor mínimo. Valor absoluto desde la cáscara de cuando se empezó (0 vuelve a ella). Devuelve cuántas puntas
    /// aplanó (1 con `incisal`); 0 si no encontró cúspides.
    pub fn abrasion(&mut self, mm: f32, incisal: bool) -> Result<u32, JsError> {
        if !(0.0..=1.5).contains(&mm) { return Err(JsError::new("Abrasión entre 0 y 1,5 mm.")); }
        self.base_transformacion = None; self.base_zonas = None; self.base_tirar = None;
        if self.base_abrasion.is_none() {
            self.empezar_trazo();
            let curva = &self.s.curva;
            let origen = if curva.is_empty() { self.s.malla.center() } else { curva.iter().copied().sum::<Vec3>() / curva.len() as f32 };
            let (puntas, _) = puntos_para_fijar(&self.s.malla, origen, self.s.eje_insercion, 1.5, 0.3);
            self.base_abrasion = Some((self.s.malla.clone(), puntas));
        }
        let (base, puntas) = self.base_abrasion.as_ref().unwrap();
        let curva = &self.s.curva;
        let origen = if curva.is_empty() { base.center() } else { curva.iter().copied().sum::<Vec3>() / curva.len() as f32 };
        let mut m = if incisal { abrasion_incisal(base, origen, self.s.eje_insercion, mm) } else { abrasion(base, origen, self.s.eje_insercion, puntas, mm, 2.5) };
        if frenar_espesor(base, &mut m, self.s.espesor_min) > 0 { m.compute_normals(); }
        let n = if incisal { 1 } else { puntas.len() as u32 };
        let antes = base.positions.clone();
        self.s.malla = m;
        if !self.fijo.is_empty() { respetar_fijos(&mut self.s.malla.positions, &antes, &self.fijo); self.s.malla.compute_normals(); }
        Ok(n)
    }

    /// Suelta lo que se tiraba: el próximo tirón empieza desde acá.
    pub fn soltar_tirar(&mut self) { self.base_tirar = None; }

    fn recalcular_tirar(&mut self) {
        self.pesos_tirar = pesos_tirar_con(&self.s.malla, &self.movil, &self.quieto, &self.elastico, self.banda_mm, &self.s.curva, 1.0);
    }

    /// Rehace lo último deshecho. Devuelve false si no había nada.
    pub fn rehacer(&mut self) -> bool {
        match self.rehechos.pop() {
            Some(p) => {
                let n = self.s.malla.positions.len();
                self.historia.push(std::mem::replace(&mut self.s.malla, p));
                self.s.malla.compute_normals();
                self.si_cambio_la_malla(n);
                self.morph = None; self.base_transformacion = None; self.base_zonas = None; self.base_tirar = None; self.base_abrasion = None; self.base_disco = None;
                true
            }
            None => false,
        }
    }

    #[wasm_bindgen(getter)] pub fn rehechos(&self) -> usize { self.rehechos.len() }
    /// Cuánto queda fijo cada vértice (0 libre, 1 fijo), para pintarlo; vacío si no hay nada fijo.
    #[wasm_bindgen(getter)] pub fn pesos_fijos(&self) -> Vec<f32> { self.fijo.clone() }

    /// Toma la superficie en (x, y, z) con un radio de influencia, para arrastrarla con `morph_mover`.
    pub fn morph_tomar(&mut self, x: f32, y: f32, z: f32, radio_mm: f32) -> Result<(), JsError> {
        if !(0.5..=8.0).contains(&radio_mm) { return Err(JsError::new("Radio del morph entre 0,5 y 8 mm.")); }
        self.empezar_trazo();
        self.morph = Some(CrownSculptor::prepare_morph_session(&self.s.malla, Vec3::new(x, y, z), radio_mm));
        self.base_morph = if self.fijo.is_empty() { None } else { Some(self.s.malla.positions.clone()) };
        Ok(())
    }

    /// Arrastra lo tomado (desplazamiento desde donde se tomó, en mm). `normal`: sólo a lo largo de la normal.
    pub fn morph_mover(&mut self, dx: f32, dy: f32, dz: f32, normal: bool) {
        if let Some(ses) = &self.morph {
            self.s.malla = CrownSculptor::apply_morph_drag(ses, Vec3::new(dx, dy, dz), self.s.espesor_min, normal);
            if let Some(b) = self.base_morph.take() { self.respetar_fijo(&b); self.base_morph = Some(b); }
        }
    }

    pub fn morph_soltar(&mut self) { self.morph = None; self.base_morph = None; }

    /// LO DE AL LADO: la arcada (con los vecinos) y el antagonista, como STL en las coordenadas del Motor. Sólo se guarda
    /// lo que queda a menos de 6 mm de la pieza. Devuelve cuántos triángulos quedaron de cada uno.
    pub fn entorno(&mut self, arcada_stl: &[u8], antagonista_stl: &[u8]) -> Result<Vec<u32>, JsError> {
        let (lo, hi) = self.s.malla.positions.iter().fold((Vec3::splat(f32::MAX), Vec3::splat(f32::MIN)), |(a, b), p| (a.min(*p), b.max(*p)));
        let (lo, hi) = (lo - Vec3::splat(6.0), hi + Vec3::splat(6.0));
        let recorte = |m: TriMeshData| -> TriMeshData {
            let dentro = |v: u32| { let p = m.positions[v as usize]; p.cmpge(lo).all() && p.cmple(hi).all() };
            let caras: Vec<[u32; 3]> = m.indices.iter().filter(|t| t.iter().any(|&v| dentro(v))).copied().collect();
            TriMeshData::new(m.positions.clone(), caras)
        };
        let mut n = Vec::new();
        for (bytes, dest) in [(arcada_stl, 0), (antagonista_stl, 1)] {
            let col = if bytes.is_empty() { None } else { let m = recorte(stl_desde_bytes(bytes)?); n.push(m.indices.len() as u32); MeshCollider::from_mesh(&m) };
            if bytes.is_empty() { n.push(0); }
            if dest == 0 { self.vecinos = col; } else { self.antagonista = col; }
        }
        Ok(n)
    }

    /// RECORTAR CONTRA LO DE AL LADO (`sculpt::recortar_contra`): lo que de la cara externa queda más cerca que la
    /// holgura de los vecinos (o del antagonista), o adentro, sale hasta la holgura; junto al margen (1 mm) no se toca, y
    /// el espesor mínimo manda. Es un trazo (se deshace). Holguras entre −0,3 y 1 mm (las del paso de oclusión, con su
    /// fuente). Devuelve [movidos, frenados por el espesor, siguen cerca de los vecinos, siguen cerca del antagonista].
    pub fn recortar(&mut self, holgura_vecinos_mm: f32, holgura_antagonista_mm: f32) -> Result<Vec<u32>, JsError> {
        if !(-0.3..=1.0).contains(&holgura_vecinos_mm) || !(-0.3..=1.0).contains(&holgura_antagonista_mm) {
            return Err(JsError::new("Holguras para recortar entre −0,3 y 1 mm."));
        }
        if self.vecinos.is_none() && self.antagonista.is_none() { return Err(JsError::new("Falta cargar los vecinos y el antagonista (`entorno`).")); }
        self.empezar_trazo();
        self.base_transformacion = None; self.base_zonas = None; self.base_tirar = None; self.base_abrasion = None; self.base_disco = None;
        let base = self.s.malla.clone();
        let mut m = base.clone();
        let curva = self.s.curva.clone();
        let mut movidos = 0;
        // en los rincones (entre el vecino y la encía, o entre los dos lados de una tronera) sacar un vértice de una
        // superficie lo acerca a otra: se repite hasta que no se mueva nada (4 pasadas como mucho)
        for _ in 0..4 {
            let mut k = 0;
            if let Some(c) = &self.vecinos { k += recortar_contra(&mut m, c, holgura_vecinos_mm, &curva, 1.0); }
            if let Some(c) = &self.antagonista { k += recortar_contra(&mut m, c, holgura_antagonista_mm, &curva, 1.0); }
            movidos += k;
            if k == 0 { break; }
        }
        let frenados = frenar_espesor(&base, &mut m, self.s.espesor_min);
        m.compute_normals();
        let sv = self.vecinos.as_ref().map_or(0, |c| siguen_cerca(&m, c, holgura_vecinos_mm, 0.01, &curva, 1.0));
        let sa = self.antagonista.as_ref().map_or(0, |c| siguen_cerca(&m, c, holgura_antagonista_mm, 0.01, &curva, 1.0));
        self.s.malla = m;
        Ok(vec![movidos, frenados, sv, sa])
    }

    /// DISCO DE CORTE: se coloca con un clic sobre la cara (x, y, z); devuelve la normal de ahí (hacia afuera), que es la
    /// del disco sin inclinar.
    pub fn disco_colocar(&mut self, x: f32, y: f32, z: f32) -> Vec<f32> {
        let p = Vec3::new(x, y, z);
        let n = normal_media(&self.s.malla, p, 1.0);
        self.base_transformacion = None; self.base_zonas = None; self.base_tirar = None; self.base_abrasion = None;
        self.empezar_trazo();
        self.base_disco = Some((self.s.malla.clone(), p, n));
        vec![n.x, n.y, n.z]
    }

    /// Corta con el disco colocado: el plano entra `profundidad_mm` (0–2) desde el clic, inclinado `giro_a`/`giro_b`
    /// grados (±40) sobre dos ejes perpendiculares a la normal, en un disco de `radio_mm` (0,5–6). Absoluto desde que se
    /// colocó; el espesor mínimo manda. Devuelve [cortados, frenados por el espesor].
    pub fn disco(&mut self, profundidad_mm: f32, giro_a: f32, giro_b: f32, radio_mm: f32) -> Result<Vec<u32>, JsError> {
        if !(0.0..=2.0).contains(&profundidad_mm) || giro_a.abs() > 40.0 || giro_b.abs() > 40.0 || !(0.5..=6.0).contains(&radio_mm) {
            return Err(JsError::new("Disco: profundidad 0–2 mm, inclinación ±40°, radio 0,5–6 mm."));
        }
        let (base, p, n) = match &self.base_disco { Some(b) => b.clone(), None => return Err(JsError::new("Primero colocá el disco con un clic sobre la cara.")) };
        let (u, v, _) = build_orthonormal_basis(n);
        let nr = (Quat::from_axis_angle(u, giro_a.to_radians()) * Quat::from_axis_angle(v, giro_b.to_radians())) * n;
        let (mut m, c) = cortar_disco(&base, p - n * profundidad_mm, nr, radio_mm);
        let f = frenar_espesor(&base, &mut m, self.s.espesor_min);
        if f > 0 { m.compute_normals(); }
        let antes = base.positions.clone();
        self.s.malla = m;
        if !self.fijo.is_empty() { self.respetar_fijo(&antes); }
        self.base_disco = Some((base, p, n));
        Ok(vec![c, f])
    }

    /// Suelta el disco: el próximo se coloca de nuevo.
    pub fn disco_soltar(&mut self) { self.base_disco = None; }

    /// Vuelve al estado anterior al último trazo. Devuelve false si no había nada que deshacer.
    pub fn deshacer(&mut self) -> bool {
        match self.historia.pop() {
            Some(p) => {
                let n = self.s.malla.positions.len();
                self.rehechos.push(std::mem::replace(&mut self.s.malla, p));
                self.s.malla.compute_normals();
                self.si_cambio_la_malla(n); self.morph = None; self.base_transformacion = None; self.base_zonas = None; self.base_tirar = None; self.base_abrasion = None; self.base_disco = None; true
            }
            None => false,
        }
    }

    /// Mover, girar y escalar la ANATOMÍA (`transform_adapted_crown_body`): en el marco de la pieza (z = eje de
    /// inserción, origen en el centro del margen), con el borde junto al margen y el intradós fijos (el peso sube de 0 en
    /// el margen a 1 lejos de él). Siempre desde la cáscara de cuando se empezó: los valores son absolutos, no se suman.
    /// Desplazamiento ±2 mm, giro ±20°, escala 0,8–1,2 por eje.
    #[allow(clippy::too_many_arguments)]
    pub fn transformar(&mut self, tx: f32, ty: f32, tz: f32, rx: f32, ry: f32, rz: f32, sx: f32, sy: f32, sz: f32) -> Result<(), JsError> {
        if [tx, ty, tz].iter().any(|v| v.abs() > 2.0) || [rx, ry, rz].iter().any(|v| v.abs() > 20.0)
            || [sx, sy, sz].iter().any(|v| !(0.8..=1.2).contains(v)) {
            return Err(JsError::new("Mover ±2 mm, girar ±20°, escalar entre 0,8 y 1,2."));
        }
        self.base_zonas = None; self.base_tirar = None; self.base_abrasion = None; self.base_disco = None;
        if self.base_transformacion.is_none() {
            self.empezar_trazo();
            self.base_transformacion = Some(self.s.malla.clone());
        }
        let base = self.base_transformacion.as_ref().unwrap();
        self.s.malla = CrownSculptor::transform_adapted_crown_body(base, &self.s.curva, self.s.eje_insercion,
            Vec3::new(tx, ty, tz), Vec3::new(rx, ry, rz), None, Vec3::new(sx, sy, sz), None, self.s.espesor_min);
        Ok(())
    }

    /// Deja fija la transformación actual (y el modelado por zonas): la próxima empieza desde acá.
    pub fn fijar_transformacion(&mut self) { self.base_transformacion = None; self.base_zonas = None; self.base_abrasion = None; self.base_disco = None; }

    /// MODELADO ANATÓMICO POR ZONAS (`apply_regional_morphing` de Apex, su «morphing anatómico» de la v0.6.2): sube o
    /// baja las cúspides, ahonda o llena la fosa y abomba o adelgaza el ecuador, en el marco de la pieza (z = eje de
    /// inserción), con el borde junto al margen fijo. Valores absolutos desde la cáscara de cuando se empezó.
    /// Cúspides ±1,5 mm, fosa y ecuador ±1,2 mm (los rangos de la herramienta de Apex, no cotas clínicas).
    /// Apex no cuida el espesor acá; nosotros sí: ningún punto externo que el modelado acerque al intradós queda por
    /// debajo del espesor mínimo del material (o de lo que tenía, si ya era menos: la rampa junto al margen).
    /// Devuelve cuántos puntos frenó el tope del espesor (la contraprueba de que el tope trabaja).
    pub fn zonas(&mut self, cuspides_mm: f32, fosa_mm: f32, ecuador_mm: f32) -> Result<u32, JsError> {
        if cuspides_mm.abs() > 1.5 || fosa_mm.abs() > 1.2 || ecuador_mm.abs() > 1.2 {
            return Err(JsError::new("Cúspides ±1,5 mm; fosa y ecuador ±1,2 mm."));
        }
        self.base_transformacion = None; self.base_tirar = None; self.base_abrasion = None; self.base_disco = None;
        if self.base_zonas.is_none() {
            self.empezar_trazo();
            self.base_zonas = Some(self.s.malla.clone());
        }
        let base = self.base_zonas.as_ref().unwrap();
        let mut m = CrownSculptor::apply_regional_morphing(base, &self.s.curva, self.s.eje_insercion, cuspides_mm, fosa_mm, ecuador_mm);
        let frenados = frenar_espesor(base, &mut m, self.s.espesor_min);
        if frenados > 0 { m.compute_normals(); }
        self.s.malla = m;
        Ok(frenados)
    }

    /// La cáscara esculpida, como `Solido` nuevo (con la auditoría de la cáscara original: el Motor la vuelve a medir).
    pub fn terminar(&self) -> Solido { self.s.con(self.s.malla.clone()) }
}

/// EL EJE COMÚN DEL PUENTE (`compute_common_bridge_insertion_axis`, Apex v0.6.6): busca la dirección que menos
/// voladizos de margen y menos paredes retentivas deja en TODOS los pilares a la vez (candidatos en conos de 5° a 60°
/// alrededor de la media de los hemisferios de cada tallado, y dos refinados de 3,5° y 1,2°). Se agregan los pilares
/// (cada uno con su margen y su escaneo) y `calcular(pista)` devuelve [x, y, z, voladizos].
#[wasm_bindgen]
#[derive(Default)]
pub struct EjeComun { pilares: Vec<(TriMeshData, Vec<Vec3>)> }

#[wasm_bindgen]
impl EjeComun {
    #[wasm_bindgen(constructor)]
    pub fn new() -> EjeComun { EjeComun::default() }

    pub fn agregar(&mut self, ctl: &ControladorMargen) {
        self.pilares.push((ctl.malla.clone(), ctl.c.curve_points.clone()));
    }

    pub fn calcular(&self, pista: Vec<f32>) -> Result<Vec<f32>, JsError> {
        if pista.len() != 3 || self.pilares.len() < 2 { return Err(JsError::new("Hacen falta dos pilares y un eje de partida.")); }
        let mallas: Vec<&TriMeshData> = self.pilares.iter().map(|p| &p.0).collect();
        let margenes: Vec<Vec<Vec3>> = self.pilares.iter().map(|p| p.1.clone()).collect();
        let (ax, voladizos) = CrownDesigner::compute_common_bridge_insertion_axis(&mallas, &margenes, Vec3::new(pista[0], pista[1], pista[2]));
        Ok(vec![ax.x, ax.y, ax.z, voladizos as f32])
    }
}

/// El sólido de la corona. `ctl`: el margen (su curva y la arcada, en las coordenadas del Motor). `corona_stl`: la
/// corona del paso «Corona». `eje`: la dirección oclusal (3 números). Las cotas del material van con su `fuente`
/// (regla del CAD, igual que `Material` en `Motor/ahuecar_corona.py`): sin fuente, o «supuesta», no hay sólido.
/// `radio_fresa_mm` = 0 apaga la compensación de fresa. Sin bisel: el de Apex (0,06 mm) no trae fuente.
#[wasm_bindgen]
#[allow(clippy::too_many_arguments)]
pub fn generar_solido(ctl: &ControladorMargen, corona_stl: &[u8], eje: Vec<f32>, espaciador_mm: f32, espacio_margen_mm: f32,
                      rampa_mm: f32, espesor_minimo_mm: f32, radio_fresa_mm: f32, eje_fijo: bool, fuente: String) -> Result<Solido, JsError> {
    armar_solido(ctl, corona_stl, eje, espaciador_mm, espacio_margen_mm, rampa_mm, espesor_minimo_mm, radio_fresa_mm, eje_fijo, fuente, None)
}

/// LA INCRUSTACIÓN O EL ONLAY (Apex v0.6.6, `generate_laminar_or_cavity_restoration`): las mismas cotas y la misma
/// regla de la fuente que `generar_solido`; `ctl` es el borde de la cavidad y `corona_stl` la pieza colocada (su cara de
/// afuera es la de la restauración). El intradós sigue el piso y las paredes de la cavidad al espaciador. `onlay`: cubre
/// cúspides (el espesor mínimo se levanta más; la incrustación queda dentro de las paredes).
#[wasm_bindgen]
#[allow(clippy::too_many_arguments)]
pub fn generar_incrustacion(ctl: &ControladorMargen, pieza_stl: &[u8], eje: Vec<f32>, espaciador_mm: f32, espacio_margen_mm: f32,
                            rampa_mm: f32, espesor_minimo_mm: f32, radio_fresa_mm: f32, onlay: bool, fuente: String) -> Result<Solido, JsError> {
    armar_solido(ctl, pieza_stl, eje, espaciador_mm, espacio_margen_mm, rampa_mm, espesor_minimo_mm, radio_fresa_mm, true, fuente,
                 Some(if onlay { "Onlay" } else { "Inlay" }))
}

#[allow(clippy::too_many_arguments)]
fn armar_solido(ctl: &ControladorMargen, corona_stl: &[u8], eje: Vec<f32>, espaciador_mm: f32, espacio_margen_mm: f32,
                rampa_mm: f32, espesor_minimo_mm: f32, radio_fresa_mm: f32, eje_fijo: bool, fuente: String, cavidad: Option<&str>) -> Result<Solido, JsError> {
    let f = fuente.trim().to_lowercase();
    if f.is_empty() || f.contains("supuest") {
        return Err(JsError::new("Sin fuente no hay sólido: el espaciador, el espesor mínimo y la fresa salen del fabricante del material o de la literatura, y se declara de dónde."));
    }
    if !(0.0 < espaciador_mm && espaciador_mm < 0.5) { return Err(JsError::new(&format!("Espaciador de {espaciador_mm} mm: fuera de todo rango de cementado."))); }
    if !(0.0..=0.2).contains(&espacio_margen_mm) { return Err(JsError::new(&format!("Espacio en el margen de {espacio_margen_mm} mm: fuera de rango (0 a 0,2 mm)."))); }
    if !(0.0..3.0).contains(&rampa_mm) { return Err(JsError::new(&format!("Rampa de {rampa_mm} mm: fuera de rango."))); }
    if !(0.1 < espesor_minimo_mm && espesor_minimo_mm < 3.0) { return Err(JsError::new(&format!("Espesor mínimo de {espesor_minimo_mm} mm: fuera de rango."))); }
    if !(0.0..=1.25).contains(&radio_fresa_mm) { return Err(JsError::new(&format!("Radio de fresa de {radio_fresa_mm} mm: fuera de rango (0 a 1,25 mm)."))); }
    if eje.len() != 3 { return Err(JsError::new("El eje oclusal son 3 números.")); }
    let curva = &ctl.c.curve_points;
    if curva.len() < 8 { return Err(JsError::new("Falta el margen: hacen falta al menos 3 anclajes.")); }
    let mut corona = stl_desde_bytes(corona_stl)?;
    corona.compute_normals();
    let mut p = DesignParameters::default();
    p.cement_gap_mm = espaciador_mm;
    p.marginal_gap_mm = espacio_margen_mm;
    p.margin_ramp_width_mm = rampa_mm;
    p.min_thickness_mm = espesor_minimo_mm;
    p.drill_compensation_enabled = radio_fresa_mm > 0.0;
    p.drill_radius_mm = radio_fresa_mm;
    p.drill_compensation_offset_mm = 0.0;
    p.margin_bevel_mm = 0.0;
    p.lock_insertion_axis = eje_fijo;
    let ax = Vec3::new(eje[0], eje[1], eje[2]).normalize_or_zero();
    let (c, a) = match cavidad {
        Some(tipo) => {
            p.process_type = tipo.to_string();
            p.auto_adapt_antagonist = false;   // la oclusión ya la ajustó el paso «Oclusión» sobre la pieza
            CrownDesigner::generate_cavity_restoration_from_positioned_tooth(&ctl.malla, curva, &corona, ax, &p, None)
        }
        None => CrownDesigner::generate_crown_from_positioned_tooth(&ctl.malla, curva, &corona, ax, &p, None),
    }
    .map_err(|e| JsError::new(&e))?;
    Ok(Solido {
        valida: a.valid_for_production,
        expuestos: a.exposed_die_points,
        penetracion_mm: a.max_penetration_mm,
        eje_corregido: a.auto_adjusted_axis,
        eje: vec![a.effective_axis.x, a.effective_axis.y, a.effective_axis.z],
        aviso: a.warning_message,
        malla: c,
        espesor_min: espesor_minimo_mm,
        rampa: rampa_mm,
        curva: curva.clone(),
        eje_insercion: ax,
        eje_propuesto: vec![],
    })
}

/// El sólido de la CARILLA (`crate::carilla`, código propio: Apex no trae flujo de carilla y su cáscara de corona deja
/// un ala más allá del margen). `ctl`: el margen alrededor de la ventana; `pieza_stl`: la pieza de «Oclusión». El eje
/// de inserción lo propone `carilla::eje_propuesto` (vestibular) y sale en `eje`. Las cotas con `fuente`, como en
/// `generar_solido`; el espesor no se fuerza acá: lo juzga «Sólido» y lo sube «Reforzar espesor».
/// `eje_pedido`: vacío = el propuesto; con 3 números, el eje que inclinó el profesional (se orienta hacia afuera como el
/// propuesto). En `eje_propuesto` vuelve siempre el propuesto, para que la pantalla diga cuánto se apartó.
#[wasm_bindgen]
pub fn generar_carilla(ctl: &ControladorMargen, pieza_stl: &[u8], espaciador_mm: f32, espacio_margen_mm: f32, rampa_mm: f32,
                       espesor_minimo_mm: f32, fuente: String, eje_pedido: Vec<f32>) -> Result<Solido, JsError> {
    let f = fuente.trim().to_lowercase();
    if f.is_empty() || f.contains("supuest") {
        return Err(JsError::new("Sin fuente no hay carilla: el espaciador y el espesor mínimo salen del fabricante del material o de la literatura, y se declara de dónde."));
    }
    if !(0.0 < espaciador_mm && espaciador_mm < 0.5) { return Err(JsError::new(&format!("Espaciador de {espaciador_mm} mm: fuera de todo rango de cementado."))); }
    if !(0.0..=0.2).contains(&espacio_margen_mm) { return Err(JsError::new(&format!("Espacio en el margen de {espacio_margen_mm} mm: fuera de rango (0 a 0,2 mm)."))); }
    if !(0.1..3.0).contains(&rampa_mm) { return Err(JsError::new(&format!("Rampa de {rampa_mm} mm: fuera de rango (0,1 a 3 mm)."))); }
    if !(0.1 < espesor_minimo_mm && espesor_minimo_mm < 3.0) { return Err(JsError::new(&format!("Espesor mínimo de {espesor_minimo_mm} mm: fuera de rango."))); }
    let curva = &ctl.c.curve_points;
    if curva.len() < 8 { return Err(JsError::new("Falta el margen: hacen falta al menos 3 anclajes.")); }
    let mut pieza = stl_desde_bytes(pieza_stl)?;
    pieza.compute_normals();
    let propuesto = crate::carilla::eje_propuesto(&ctl.malla, curva).map_err(|e| JsError::new(&e))?;
    let eje = match eje_pedido.as_slice() {
        [] => propuesto,
        [x, y, z] => {
            let e = Vec3::new(*x, *y, *z).normalize_or_zero();
            if e == Vec3::ZERO || !e.is_finite() { return Err(JsError::new("El eje pedido no es una dirección.")); }
            if e.dot(propuesto) < 0.0 { -e } else { e }
        }
        _ => return Err(JsError::new("El eje pedido son 3 números (o ninguno, para el propuesto).")),
    };
    let p = crate::carilla::ParamCarilla { espaciador_mm, espacio_margen_mm, rampa_mm };
    let c = crate::carilla::generar(&ctl.malla, curva, &pieza, eje, &p).map_err(|e| JsError::new(&e))?;
    let aviso = if c.cemento_comido > 0 {
        format!("junto al margen, en {} puntos el chaflán no alcanza para el cemento: ahí la pared queda de 2 µm.", c.cemento_comido)
    } else { String::new() };
    Ok(Solido {
        valida: true,
        expuestos: 0,
        penetracion_mm: 0.0,
        eje_corregido: false,
        eje: vec![eje.x, eje.y, eje.z],
        aviso,
        malla: c.malla,
        espesor_min: espesor_minimo_mm,
        rampa: rampa_mm,
        curva: curva.clone(),
        eje_insercion: eje,
        eje_propuesto: vec![propuesto.x, propuesto.y, propuesto.z],
    })
}

// ══ EL PUENTE ════════════════════════════════════════════════════════════════════════════════════════════════════
// Los pilares son los sólidos de «Sólido» (uno por pilar); el póntico sale de `crate::puente::colocar_pontico` y pasa
// por «Oclusión» en el Motor como cualquier corona; la fusión es `fuse_bridge_watertight` (con las rendijas de las
// costuras relajadas en el lugar: Geometria/NOTICE.md). El área real de cada conector la mide el Motor
// (`medir_puente`): la que se apunta acá no es la que queda.

/// El póntico colocado en el hueco: la malla, su anillo virtual (hace de margen en «Oclusión»), el hueco entre las
/// coronas y lo que medía la pieza de biblioteca antes de comprimirla para que entre.
#[wasm_bindgen]
pub struct Pontico {
    malla: TriMeshData,
    anillo: Vec<Vec3>,
    hueco_mm: f32,
    md_biblioteca_mm: f32,
}

#[wasm_bindgen]
impl Pontico {
    #[wasm_bindgen(getter)] pub fn posiciones(&self) -> Vec<f32> { plano(&self.malla.positions) }
    #[wasm_bindgen(getter)] pub fn indices(&self) -> Vec<u32> { self.malla.indices.iter().flat_map(|t| *t).collect() }
    #[wasm_bindgen(getter)] pub fn anillo(&self) -> Vec<f32> { plano(&self.anillo) }
    #[wasm_bindgen(getter)] pub fn hueco_mm(&self) -> f32 { self.hueco_mm }
    #[wasm_bindgen(getter)] pub fn md_biblioteca_mm(&self) -> f32 { self.md_biblioteca_mm }

    /// Asienta la base del póntico sobre el reborde (`smart_adapt_pontic_to_gingiva` de Apex): lo que se mete en la encía
    /// se retira y la base que flota baja, hasta `separacion_mm` por encima de la encía por el eje del puente (negativa =
    /// comprime el tejido, como el póntico ovoide). La encía es la arcada del margen (`encia`). La separación es una cota
    /// clínica: sin `fuente` no se adapta. Sólo toca el 72 % de abajo del póntico: la cara oclusal es de «Oclusión».
    pub fn adaptar_a_encia(&mut self, encia: &ControladorMargen, eje: Vec<f32>, separacion_mm: f32, fuente: String) -> Result<(), JsError> {
        let f = fuente.trim().to_lowercase();
        if f.is_empty() || f.contains("supuest") {
            return Err(JsError::new("Sin fuente no hay adaptación: cuánto se separa (o comprime) la base del póntico sobre la encía sale de la literatura, y se declara de dónde."));
        }
        // Apex la recorta a ±0,6 mm sin decir nada; acá se niega
        if !(-0.6..=0.6).contains(&separacion_mm) { return Err(JsError::new(&format!("Separación de {separacion_mm} mm sobre la encía: fuera de rango (−0,6 a 0,6 mm)."))); }
        if eje.len() != 3 { return Err(JsError::new("El eje del puente son 3 números.")); }
        let ax = Vec3::new(eje[0], eje[1], eje[2]).normalize_or_zero();
        // la zona del póntico (su centro, radio = medio hueco): sin ella Apex toma la corona del vecino por encía y le
        // sube los flancos proximales (medido en el reborde real, `examples/pontico_encia.rs`: 2 mm)
        let centro = self.anillo.iter().copied().sum::<Vec3>() / self.anillo.len().max(1) as f32;
        let zona = [(centro, self.hueco_mm / 2.0)];
        self.malla = SmartToolsEngine::smart_adapt_pontic_to_gingiva(&self.malla, &encia.malla, ax, separacion_mm, Some(&zona));
        Ok(())
    }
}

/// El póntico `fdi` entre los pilares `a` y `b`, por el eje del puente (3 números). Sin antagonista: los contactos
/// los ajusta «Oclusión».
#[wasm_bindgen]
pub fn colocar_pontico(fdi: i32, a: &Solido, b: &Solido, eje: Vec<f32>) -> Result<Pontico, JsError> {
    if eje.len() != 3 { return Err(JsError::new("El eje del puente son 3 números.")); }
    let c = crate::puente::colocar_pontico(fdi, &a.malla, &a.curva, &b.malla, &b.curva, Vec3::new(eje[0], eje[1], eje[2]), None)
        .map_err(|e| JsError::new(&e))?;
    Ok(Pontico { malla: c.malla, anillo: c.anillo, hueco_mm: c.hueco_mm, md_biblioteca_mm: c.md_biblioteca_mm })
}

/// Los pónticos `fdis` (en orden, del pilar `a` al `b`) en el hueco entre los dos: el hueco se reparte por el ancho MD
/// de cada pieza de biblioteca (`crate::puente::colocar_ponticos`).
#[wasm_bindgen]
pub fn colocar_ponticos(fdis: Vec<i32>, a: &Solido, b: &Solido, eje: Vec<f32>) -> Result<Vec<Pontico>, JsError> {
    if eje.len() != 3 { return Err(JsError::new("El eje del puente son 3 números.")); }
    let v = crate::puente::colocar_ponticos(&fdis, &a.malla, &a.curva, &b.malla, &b.curva, Vec3::new(eje[0], eje[1], eje[2]), None)
        .map_err(|e| JsError::new(&e))?;
    Ok(v.into_iter().map(|c| Pontico { malla: c.malla, anillo: c.anillo, hueco_mm: c.hueco_mm, md_biblioteca_mm: c.md_biblioteca_mm }).collect())
}

/// El puente que se va armando: las unidades en el orden de la arcada.
#[wasm_bindgen]
pub struct Puente {
    unidades: Vec<(i32, TriMeshData, bool)>,
    /// Cuántas de las unidades son pilares contiguos ya unidos por el Motor (`pilar_unido`).
    unidos: usize,
}

/// El puente fusionado. `conectores`: de a 9 números por conector (fdi a, fdi b, centro xyz, eje xyz, área declarada).
#[wasm_bindgen]
pub struct PuenteFusionado {
    malla: TriMeshData,
    conectores: Vec<f32>,
    estanco: bool,
    plegadas: usize,
    por_voxeles: bool,
    motivo_voxeles: String,
}

#[wasm_bindgen]
impl PuenteFusionado {
    /// La fusión topológica no cerró y Apex cayó a la unión por vóxeles: la superficie externa entera está remallada.
    #[wasm_bindgen(getter)] pub fn por_voxeles(&self) -> bool { self.por_voxeles }
    /// Qué condición de la topológica no se cumplió (vacío si no cayó a vóxeles).
    #[wasm_bindgen(getter)] pub fn motivo_voxeles(&self) -> String { self.motivo_voxeles.clone() }
    /// Diagnóstico de la relajación de costuras: [plegadas que quedaron, cuántas tocan el intradós].
    #[wasm_bindgen(getter)] pub fn plegadas_tras_relajar(&self) -> Vec<u32> {
        use std::sync::atomic::Ordering::Relaxed;
        vec![crate::geometry::connector::PLEGADAS_TRAS_RELAJAR.load(Relaxed) as u32, crate::geometry::connector::PLEGADAS_CON_INTRADOS.load(Relaxed) as u32, crate::geometry::connector::PLEGADAS_ANILLO_FIJO.load(Relaxed) as u32]
    }
    #[wasm_bindgen(getter)] pub fn posiciones(&self) -> Vec<f32> { plano(&self.malla.positions) }
    #[wasm_bindgen(getter)] pub fn indices(&self) -> Vec<u32> { self.malla.indices.iter().flat_map(|t| *t).collect() }
    #[wasm_bindgen(getter)] pub fn externos(&self) -> Vec<u8> { self.malla.is_external.iter().map(|&e| e as u8).collect() }
    #[wasm_bindgen(getter)] pub fn conectores(&self) -> Vec<f32> { self.conectores.clone() }
    #[wasm_bindgen(getter)] pub fn estanco(&self) -> bool { self.estanco }
    #[wasm_bindgen(getter)] pub fn plegadas(&self) -> usize { self.plegadas }

    /// El mismo puente con los vértices corridos (mismo orden, misma topología, mismos conectores): lo que devuelve
    /// `medir_puente` cuando agranda un conector hasta el área declarada. Se niega si cambió la cantidad de vértices o
    /// si se movió un vértice del intradós. Lo que queda se vuelve a medir del lado del Motor.
    pub fn con_posiciones(&self, posiciones: &[f32]) -> Result<PuenteFusionado, JsError> {
        let n = self.malla.positions.len();
        if posiciones.len() != 3 * n || posiciones.iter().any(|v| !v.is_finite()) {
            return Err(JsError::new(&format!("Llegaron {} números para {n} vértices (o alguno inválido).", posiciones.len())));
        }
        let mut m = self.malla.clone();
        let ext = &self.malla.is_external;
        for (i, p) in m.positions.iter_mut().enumerate() {
            let q = Vec3::new(posiciones[3 * i], posiciones[3 * i + 1], posiciones[3 * i + 2]);
            if ext.len() == n && !ext[i] && q.distance(*p) > 1e-6 {
                return Err(JsError::new("El agrandado movió el intradós: el cemento medido ya no valdría. No se acepta."));
            }
            *p = q;
        }
        m.compute_normals();
        Ok(PuenteFusionado { malla: m, conectores: self.conectores.clone(), estanco: self.estanco, plegadas: self.plegadas,
                             por_voxeles: self.por_voxeles, motivo_voxeles: self.motivo_voxeles.clone() })
    }

    /// Suma al sólido para esculpir (`para_esculpir`) un pilar más (puentes de más de dos pilares): su margen entra en la
    /// curva protegida y su espesor, si es mayor, pasa a ser el que el pincel no deja bajar.
    pub fn sumar_pilar(&self, s: &mut Solido, p: &Solido) {
        s.espesor_min = s.espesor_min.max(p.espesor_min);
        s.rampa = s.rampa.max(p.rampa);
        s.curva.extend(p.curva.iter().copied());
        s.valida = s.valida && p.valida;
        s.expuestos += p.expuestos;
        s.penetracion_mm = s.penetracion_mm.max(p.penetracion_mm);
        s.eje_corregido = s.eje_corregido || p.eje_corregido;
        if !p.aviso.is_empty() { s.aviso = [s.aviso.as_str(), p.aviso.as_str()].iter().filter(|x| !x.is_empty()).copied().collect::<Vec<_>>().join(" · "); }
    }

    /// El puente como `Solido`, para el `Esculpidor` (pincel y morph sobre el puente unido: el #3 de Apex,
    /// `ui/bridge_sculpt_panel.rs`). El espesor que el pincel no deja bajar es el MAYOR de los pilares (el más
    /// exigente); la curva son los márgenes de los dos pilares. Al terminar, se vuelve a medir con `medir_puente`
    /// (los conectores no se mueven del lugar: su área se mide de nuevo). «Mover» y «Perfil de emergencia» son de una
    /// corona: sobre el puente no están probados.
    pub fn para_esculpir(&self, a: &Solido, b: &Solido) -> Solido {
        Solido {
            malla: self.malla.clone(),
            espesor_min: a.espesor_min.max(b.espesor_min),
            rampa: a.rampa.max(b.rampa),
            curva: a.curva.iter().chain(&b.curva).copied().collect(),
            eje_insercion: a.eje_insercion,
            valida: a.valida && b.valida,
            expuestos: a.expuestos + b.expuestos,
            penetracion_mm: a.penetracion_mm.max(b.penetracion_mm),
            eje_corregido: a.eje_corregido || b.eje_corregido,
            eje: a.eje.clone(),
            aviso: [a.aviso.as_str(), b.aviso.as_str()].iter().filter(|x| !x.is_empty()).copied().collect::<Vec<_>>().join(" · "),
            eje_propuesto: vec![],
        }
    }
}

#[wasm_bindgen]
impl Puente {
    #[wasm_bindgen(constructor)]
    pub fn new() -> Puente { Puente { unidades: Vec::new(), unidos: 0 } }

    pub fn pilar(&mut self, fdi: i32, s: &Solido) { self.unidades.push((fdi, s.malla.clone(), false)); }

    /// Dos (o más) pilares contiguos que el Motor ya unió (`unir_pilares`, unión booleana): se solapaban dentro de la
    /// rampa y la fusión no une volúmenes metidos uno en otro, así que entran como UNA unidad. `externos`: 1 cara
    /// externa, 0 intradós (lo que la fusión no toca). `fdi`: el primero del grupo (Apex usa el número sólo de clave).
    pub fn pilar_unido(&mut self, fdi: i32, posiciones: Vec<f32>, indices: Vec<u32>, externos: Vec<u8>) -> Result<(), JsError> {
        let mut m = de_planos(&posiciones, &indices)?;
        if externos.len() != m.positions.len() {
            return Err(JsError::new("Los pilares unidos llegaron con un `externos` que no es uno por vértice."));
        }
        m.is_external = externos.iter().map(|&e| e != 0).collect();
        self.unidades.push((fdi, m, false));
        self.unidos += 1;
        Ok(())
    }

    /// El póntico tal como volvió de «Oclusión» (posiciones e índices planos).
    pub fn pontico(&mut self, fdi: i32, posiciones: Vec<f32>, indices: Vec<u32>) -> Result<(), JsError> {
        if posiciones.len() % 3 != 0 || indices.len() % 3 != 0 || indices.is_empty() {
            return Err(JsError::new("El póntico llegó vacío o mal formado."));
        }
        let v: Vec<Vec3> = posiciones.chunks(3).map(|c| Vec3::new(c[0], c[1], c[2])).collect();
        if indices.iter().any(|&i| i as usize >= v.len()) { return Err(JsError::new("El póntico trae índices fuera de rango.")); }
        let mut m = TriMeshData::new(v, indices.chunks(3).map(|c| [c[0], c[1], c[2]]).collect());
        m.is_external = vec![true; m.positions.len()];
        m.compute_normals();
        self.unidades.push((fdi, m, true));
        Ok(())
    }

    /// Fusiona con un conector por par contiguo. `areas_mm2[i]` es el área mínima del conector entre la unidad i y la
    /// i+1, y la pide el material: va con su `fuente` (regla del CAD); sin fuente no hay puente. 5 a 28 mm² (el rango
    /// que admite el conector de Apex: fuera de él lo recortaría sin avisar, así que acá se niega).
    /// `bajar_mm[i]`: cuánto bajar ese conector hacia gingival (0 = donde lo pone Apex; lo propone `medir_puente`
    /// cuando el conector se mete en el antagonista).
    pub fn fusionar(&self, areas_mm2: Vec<f32>, bajar_mm: Vec<f32>, eje: Vec<f32>, fuente: String) -> Result<PuenteFusionado, JsError> {
        let f = fuente.trim().to_lowercase();
        if f.is_empty() || f.contains("supuest") {
            return Err(JsError::new("Sin fuente no hay puente: el área mínima del conector la pide el material (fabricante o literatura), y se declara de dónde."));
        }
        if let Some(a) = areas_mm2.iter().find(|a| !(5.0..=28.0).contains(*a)) {
            return Err(JsError::new(&format!("Conector de {a} mm²: fuera del rango que arma el conector (5 a 28 mm²).")));
        }
        if eje.len() != 3 { return Err(JsError::new("El eje del puente son 3 números.")); }
        // sólo pilares contiguos ya unidos (dos coronas ferulizadas, sin pónticos): la unión ES el puente
        if self.unidades.len() == 1 && self.unidos == 1 {
            let m = self.unidades[0].1.clone();
            let cam = m.inspect_cam();
            return Ok(PuenteFusionado { malla: m, conectores: vec![], estanco: cam.watertight, plegadas: cam.folded_edges, por_voxeles: false, motivo_voxeles: String::new() });
        }
        let (m, cs) = crate::puente::fusionar(&self.unidades, &areas_mm2, &bajar_mm, Vec3::new(eje[0], eje[1], eje[2]))
            .map_err(|e| JsError::new(&e))?;
        let cam = m.inspect_cam();
        let conectores = cs.iter().flat_map(|c| [c.par.0 as f32, c.par.1 as f32, c.centro.x, c.centro.y, c.centro.z, c.eje.x, c.eje.y, c.eje.z, c.area_declarada_mm2]).collect();
        let por_voxeles = crate::geometry::connector::ULTIMA_FUSION_POR_VOXELES.load(std::sync::atomic::Ordering::Relaxed);
        let motivo_voxeles = if por_voxeles { crate::geometry::connector::MOTIVO_VOXELES.lock().map(|g| g.clone()).unwrap_or_default() } else { String::new() };
        Ok(PuenteFusionado { malla: m, conectores, estanco: cam.watertight, plegadas: cam.folded_edges, por_voxeles, motivo_voxeles })
    }
}

// ══ INSPECCIÓN (fase 7, #13 de docs/general-apex.md) ═══════════════════════════════════════════════════════════════════
// Un valor por vértice, para pintar la pieza. NaN = sin dato (el rayo no encontró la otra pared): se pinta aparte, no se
// inventa. Lo que decide si una pieza aprueba lo sigue midiendo el Motor; esto es para VER dónde.

fn de_planos(posiciones: &[f32], indices: &[u32]) -> Result<TriMeshData, JsError> {
    if posiciones.len() % 3 != 0 || indices.len() % 3 != 0 || indices.is_empty() {
        return Err(JsError::new("La malla son posiciones de a 3 e índices de a 3."));
    }
    let n = (posiciones.len() / 3) as u32;
    if indices.iter().any(|&i| i >= n) { return Err(JsError::new("Un índice apunta fuera de la malla.")); }
    let v = posiciones.chunks(3).map(|c| Vec3::new(c[0], c[1], c[2])).collect();
    let mut m = TriMeshData::new(v, indices.chunks(3).map(|c| [c[0], c[1], c[2]]).collect());
    m.compute_normals();
    Ok(m)
}

/// Espesor de pared por vértice (mm): rayo hacia adentro por la normal más 4 de respaldo a ±10° (Apex,
/// `compute_self_wall_thickness`). Para una cáscara (corona): lo que hay entre la cara externa y el intradós.
#[wasm_bindgen]
pub fn mapa_espesor(posiciones: &[f32], indices: &[u32]) -> Result<Vec<f32>, JsError> {
    let mut m = de_planos(posiciones, indices)?;
    m.compute_self_wall_thickness();
    Ok(m.thickness_mm)
}

/// Ángulo de cada cara contra el eje de inserción (grados, Apex `compute_undercut_angles_deg`): > 0 expulsiva, < 0
/// retentiva (socavado), 90 mira de frente al eje, −90 de espaldas.
#[wasm_bindgen]
pub fn mapa_socavado(posiciones: &[f32], indices: &[u32], eje: Vec<f32>) -> Result<Vec<f32>, JsError> {
    if eje.len() != 3 { return Err(JsError::new("El eje de inserción son 3 números.")); }
    let m = de_planos(posiciones, indices)?;
    Ok(crate::geometry::mesh_ops::compute_undercut_angles_deg(&m, Vec3::new(eje[0], eje[1], eje[2])))
}

/// Distancia de cada vértice a la superficie de otra malla (mm, sin signo; Apex `compute_distance_to_mesh`): al
/// antagonista, al muñón, al vecino. La otra va como STL (la arcada entera no se copia vértice por vértice al front).
#[wasm_bindgen]
pub fn mapa_distancia(posiciones: &[f32], indices: &[u32], otra_stl: &[u8]) -> Result<Vec<f32>, JsError> {
    let mut m = de_planos(posiciones, indices)?;
    let o = stl_desde_bytes(otra_stl)?;
    m.compute_distance_to_mesh(&o, true);
    Ok(m.occlusal_clearance_mm)
}

/// La sección del corte por plano (#14, `corte.rs`): tramos sobre el plano, 6 números cada uno (mm).
#[wasm_bindgen]
pub fn seccion_plano(posiciones: &[f32], indices: &[u32], origen: Vec<f32>, normal: Vec<f32>) -> Result<Vec<f32>, JsError> {
    if origen.len() != 3 || normal.len() != 3 { return Err(JsError::new("Origen y normal son 3 números cada uno.")); }
    let m = de_planos(posiciones, indices)?;
    let t = crate::corte::seccion_plano(&m, Vec3::new(origen[0], origen[1], origen[2]), Vec3::new(normal[0], normal[1], normal[2]));
    Ok(t.iter().flatten().flat_map(|p| [p.x, p.y, p.z]).collect())
}

/// La sección del corte por caja (#14): tramos sobre las caras de `[min, max]`, 6 números cada uno (mm).
#[wasm_bindgen]
pub fn seccion_caja(posiciones: &[f32], indices: &[u32], min: Vec<f32>, max: Vec<f32>) -> Result<Vec<f32>, JsError> {
    if min.len() != 3 || max.len() != 3 { return Err(JsError::new("Las esquinas de la caja son 3 números cada una.")); }
    let m = de_planos(posiciones, indices)?;
    let t = crate::corte::seccion_caja(&m, Vec3::new(min[0], min[1], min[2]), Vec3::new(max[0], max[1], max[2]));
    Ok(t.iter().flatten().flat_map(|p| [p.x, p.y, p.z]).collect())
}
