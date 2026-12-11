//! EL PUENTE (código propio del CAD, GPL-3.0): el póntico entre dos pilares y la fusión, sobre las funciones de Apex.
//!
//! `colocar_pontico` / `colocar_ponticos`: la pieza (o las piezas) de biblioteca en el hueco entre las dos coronas; con
//! varias, el hueco se reparte por el ancho MD de cada pieza de la biblioteca. `place_library_tooth_world`
//! la escala a ~1,26 × el anillo que se le da, pero en la base FIJA del eje (`build_orthonormal_basis`: su MD sobre u),
//! no a lo largo de la arcada, y con un piso de 3,5 mm en el anillo. Medido en el banco (docs/general-apex.md, fase 5),
//! usada tal cual queda girada y solapada con los pilares. Acá: anillo en la base u/v con el VL de los dos márgenes y el
//! MD corregido midiendo hasta que la pieza entera mida el hueco; giro sobre el eje hasta que su MD quede sobre la
//! arcada; y si el piso de la biblioteca no la deja entrar, se comprime a lo largo de la arcada desde el centro. No
//! mira el antagonista ni los contactos: eso es «Oclusión» (`Motor/ajustar_contactos.py`), igual que en la corona.
//!
//! `fusionar`: `fuse_bridge_watertight` con un conector por par contiguo, al área declarada. El área que queda la mide
//! el Motor (`Motor/puente.py`): la que apunta Apex no es la que sale.
use crate::core::case_manager::{BridgeConnectorConfig, DesignParameters};
use crate::core::library_manager::ToothLibraryManager;
use crate::geometry::connector::{compute_connector_frame, fuse_bridge_watertight};
use crate::geometry::crown::CrownDesigner;
use crate::geometry::mesh::{build_orthonormal_basis, TriMeshData};
use glam::{Quat, Vec3};

pub struct PonticoColocado {
    pub malla: TriMeshData,
    /// El anillo virtual (base del póntico), ya girado: hace de «margen» para el ajuste de contactos.
    pub anillo: Vec<Vec3>,
    /// La dirección de la arcada (de `a` a `b`, perpendicular al eje).
    pub arcada: Vec3,
    pub hueco_mm: f32,
    /// Lo que medía la pieza de biblioteca a lo largo de la arcada antes de comprimirla (si hizo falta).
    pub md_biblioteca_mm: f32,
}

fn extension(m: &TriMeshData, d: Vec3) -> (f32, f32) {
    m.positions.iter().map(|q| q.dot(d)).fold((f32::INFINITY, f32::NEG_INFINITY), |(a, b), x| (a.min(x), b.max(x)))
}

/// El póntico `fdi` entre las coronas `a` y `b` (sólidos de los pilares, con sus márgenes), por el eje `eje`.
pub fn colocar_pontico(fdi: i32, a: &TriMeshData, margen_a: &[Vec3], b: &TriMeshData, margen_b: &[Vec3], eje: Vec3,
                       antagonista: Option<&TriMeshData>) -> Result<PonticoColocado, String> {
    colocar_ponticos(&[fdi], a, margen_a, b, margen_b, eje, antagonista).map(|mut v| v.remove(0))
}

/// Los pónticos `fdis` (en orden de `a` a `b`) en el hueco entre las coronas `a` y `b`. El hueco se reparte en
/// proporción al ancho mesiodistal de cada pieza de la biblioteca (el `md` de `generate_procedural_tooth_crown`, medido
/// sobre la pieza generada: no se agrega ningún número), y cada una se coloca en su tramo como el póntico único.
pub fn colocar_ponticos(fdis: &[i32], a: &TriMeshData, margen_a: &[Vec3], b: &TriMeshData, margen_b: &[Vec3], eje: Vec3,
                        antagonista: Option<&TriMeshData>) -> Result<Vec<PonticoColocado>, String> {
    let ax = eje.normalize_or_zero();
    if ax.length_squared() < 0.5 { return Err("El eje del puente no es una dirección.".into()); }
    if fdis.is_empty() { return Err("No hay póntico que colocar.".into()); }
    if margen_a.len() < 4 || margen_b.len() < 4 { return Err("Faltan los márgenes de los pilares.".into()); }
    let d = b.center() - a.center();
    let t = (d - ax * d.dot(ax)).normalize_or_zero();
    if t.length_squared() < 0.5 { return Err("Los dos pilares están uno encima del otro por el eje: no hay arcada entre ellos.".into()); }
    let (borde_a, borde_b) = (extension(a, t).1, extension(b, t).0);
    let hueco = borde_b - borde_a;
    if hueco < 3.0 * fdis.len() as f32 {
        return Err(format!("Entre las dos coronas quedan {hueco:.1} mm: no entran {} póntico(s) (¿son contiguos?).", fdis.len()));
    }
    let w = ax.cross(t);
    let vl = |m: &[Vec3]| { let (lo, hi) = m.iter().map(|q| q.dot(w)).fold((f32::INFINITY, f32::NEG_INFINITY), |(a, b), x| (a.min(x), b.max(x))); (hi - lo) / 2.0 };
    let r_vl = 0.5 * (vl(margen_a) + vl(margen_b));
    let media = |m: &[Vec3]| m.iter().copied().sum::<Vec3>() / m.len() as f32;
    let mid = 0.5 * (media(margen_a) + media(margen_b));
    // el ancho MD de cada pieza de biblioteca: su extensión en x local (md = 2·rx en el generador)
    let anchos: Vec<f32> = fdis.iter().map(|&f| { let (lo, hi) = extension(&ToothLibraryManager::generate_procedural_tooth_crown(f), Vec3::X); hi - lo }).collect();
    let total: f32 = anchos.iter().sum();
    let mut lo = borde_a;
    let mut out = Vec::with_capacity(fdis.len());
    for (&fdi, &an) in fdis.iter().zip(&anchos) {
        let hi = lo + hueco * an / total;
        out.push(colocar_en_tramo(fdi, lo, hi, t, ax, r_vl, mid, antagonista));
        lo = hi;
    }
    Ok(out)
}

/// Un póntico en el tramo `[lo, hi]` de la arcada (medido sobre `t`), con el radio VL de los márgenes y su línea media.
fn colocar_en_tramo(fdi: i32, lo_t: f32, hi_t: f32, t: Vec3, ax: Vec3, r_vl: f32, mid: Vec3, antagonista: Option<&TriMeshData>) -> PonticoColocado {
    let hueco = hi_t - lo_t;
    let centro = mid + t * ((lo_t + hi_t) / 2.0 - mid.dot(t));
    let p = DesignParameters { auto_adapt_antagonist: false, ..DesignParameters::default() };
    let (u, v, _) = build_orthonormal_basis(ax);
    let anillo_de = |r_md: f32| -> Vec<Vec3> {
        (0..32).map(|i| { let g = std::f32::consts::TAU * i as f32 / 32.0; centro + u * (r_md * g.cos()) + v * (r_vl * g.sin()) }).collect()
    };
    let giro = Quat::from_axis_angle(ax, u.cross(t).dot(ax).atan2(u.dot(t)));
    let lib = ToothLibraryManager::generate_procedural_tooth_crown(fdi);
    let colocar = |anillo: &[Vec3]| {
        let mut pz = CrownDesigner::place_library_tooth_world(&lib, anillo, ax, &p, None, antagonista);
        for q in pz.positions.iter_mut() { *q = centro + giro * (*q - centro); }
        let (lo, hi) = extension(&pz, t);
        (pz, hi - lo)
    };
    let mut r_md = ((hueco - 2.0 * p.proximal_contact_offset_mm) / 1.26 / 2.0).max(1.75);
    let (mut pz, mut md) = colocar(&anillo_de(r_md));
    for _ in 0..4 {
        if (md / hueco - 1.0).abs() < 0.01 { break; }
        r_md = (r_md * hueco / md).max(1.75);
        (pz, md) = colocar(&anillo_de(r_md));
    }
    let md_biblioteca_mm = md;
    if md > hueco {
        let k = hueco / md;
        for q in pz.positions.iter_mut() { let s = (*q - centro).dot(t); *q -= t * (s * (1.0 - k)); }
    }
    // la pieza comprimida/girada vuelve a quedar centrada en su tramo
    let (lo, hi) = extension(&pz, t);
    let corr = t * ((lo_t + hi_t) / 2.0 - (lo + hi) / 2.0);
    for q in pz.positions.iter_mut() { *q += corr; }
    pz.compute_normals();
    let anillo = anillo_de(r_md).into_iter().map(|q| centro + giro * (q - centro) + corr).collect();
    PonticoColocado { malla: pz, anillo, arcada: t, hueco_mm: hueco, md_biblioteca_mm }
}

pub struct ConectorFusionado {
    pub par: (i32, i32),
    pub centro: Vec3,
    pub eje: Vec3,
    pub area_declarada_mm2: f32,
}

/// Las unidades `(fdi, malla, es_póntico)` en orden de la arcada, unidas por un conector por par contiguo con el
/// área `areas_mm2[i]` (entre la unidad i y la i+1), bajado `bajar_mm[i]` hacia gingival por el eje (el
/// `center_offset` de Apex). Medido en el banco: la elipse del conector (1,15 × más alta que ancha, centrada en la
/// tronera) asoma por arriba del reborde marginal en los huecos angostos y se mete en el antagonista (9 de 25 puentes,
/// hasta 0,75 mm); `medir_puente` dice cuánto bajar cada uno. Devuelve la malla fusionada y el centro y eje de cada
/// conector (los necesita el Motor para medir el área real).
pub fn fusionar(unidades: &[(i32, TriMeshData, bool)], areas_mm2: &[f32], bajar_mm: &[f32], eje: Vec3) -> Result<(TriMeshData, Vec<ConectorFusionado>), String> {
    if unidades.len() < 2 { return Err("Un puente son al menos dos unidades.".into()); }
    if areas_mm2.len() != unidades.len() - 1 { return Err(format!("{} unidades piden {} conectores, llegaron {}.", unidades.len(), unidades.len() - 1, areas_mm2.len())); }
    if !unidades.first().is_some_and(|u| !u.2) || !unidades.last().is_some_and(|u| !u.2) {
        return Err("Un puente empieza y termina en un pilar: un póntico en el extremo es un cantiléver.".into());
    }
    if bajar_mm.len() != areas_mm2.len() { return Err("Cada conector lleva cuánto bajarlo (0 = donde lo pone Apex).".into()); }
    if let Some(b) = bajar_mm.iter().find(|b| !(0.0..=2.0).contains(*b)) {
        return Err(format!("Bajar el conector {b} mm: fuera de rango (0 a 2 mm)."));
    }
    let ax = eje.normalize_or_zero();
    let cfgs: Vec<BridgeConnectorConfig> = unidades.windows(2).zip(areas_mm2.iter().zip(bajar_mm))
        .map(|(par, (&area, &b))| {
            let mut c = BridgeConnectorConfig::for_pair_and_area(par[0].0, par[1].0, area);
            c.center_offset = (-ax * b).to_array();
            c
        }).collect();
    let mut conectores = Vec::new();
    for (par, (cfg, &area)) in unidades.windows(2).zip(cfgs.iter().zip(areas_mm2)) {
        let fr = compute_connector_frame(&par[0].1, &par[1].1, ax, cfg);
        conectores.push(ConectorFusionado { par: (par[0].0, par[1].0), centro: fr.center, eje: fr.t_axis, area_declarada_mm2: area });
    }
    let refs: Vec<(&BridgeConnectorConfig, Vec3)> = cfgs.iter().map(|c| (c, ax)).collect();
    let m = fuse_bridge_watertight(unidades, &refs);
    if m.is_empty() { return Err("La fusión no devolvió nada.".into()); }
    Ok((m, conectores))
}
