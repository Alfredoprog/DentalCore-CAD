//! LA SECCIÓN DEL CORTE (código propio del CAD, GPL-3.0). Fase 7 (#14) de `docs/general-apex.md`.
//!
//! El recorte lo hace Apex (`clip_by_plane`, `clip_by_box`); acá sólo se toma, de lo que queda, el contorno que cae
//! SOBRE el plano o las caras de la caja: las aristas de borde del recorte con los dos extremos en el corte. Los bordes
//! propios de un escaneo abierto no son sección y no se cuentan (quedan fuera del plano).
//!
//! Medido contra formas de valor conocido en `examples/inspeccion_analitica.rs`.
use crate::geometry::mesh::TriMeshData;
use crate::geometry::mesh_ops::{clip_by_box, clip_by_plane};
use glam::Vec3;
use std::collections::HashMap;

/// Tolerancia para decir que un punto del recorte está sobre el corte (mm). Los puntos nuevos de Apex caen exactos
/// (interpolación sobre la arista); los que ya estaban a menos de 1e-5 Apex los toma como del plano.
const SOBRE_CORTE_MM: f32 = 1e-3;

fn aristas_de_borde(m: &TriMeshData) -> Vec<(u32, u32)> {
    let mut cuenta: HashMap<(u32, u32), u32> = HashMap::new();
    for t in &m.indices {
        for k in 0..3 {
            let (a, b) = (t[k], t[(k + 1) % 3]);
            *cuenta.entry(if a < b { (a, b) } else { (b, a) }).or_insert(0) += 1;
        }
    }
    cuenta.into_iter().filter(|&(_, n)| n == 1).map(|(e, _)| e).collect()
}

fn sobre<F: Fn(Vec3) -> bool>(m: &TriMeshData, en_corte: F) -> Vec<[Vec3; 2]> {
    aristas_de_borde(m)
        .into_iter()
        .map(|(a, b)| [m.positions[a as usize], m.positions[b as usize]])
        .filter(|[p, q]| en_corte(*p) && en_corte(*q))
        .collect()
}

/// Sólo los triángulos que cruzan el corte: los que quedan enteros de un lado no aportan sección, y recortar la arcada
/// entera (cientos de miles) en cada movimiento del control no hace falta. Los vértices se reusan tal cual.
fn los_que_cruzan<F: Fn(&[Vec3; 3]) -> bool>(m: &TriMeshData, cruza: F) -> TriMeshData {
    let ind = m.indices.iter().copied()
        .filter(|t| cruza(&[m.positions[t[0] as usize], m.positions[t[1] as usize], m.positions[t[2] as usize]]))
        .collect();
    TriMeshData::new(m.positions.clone(), ind)
}

/// Los tramos de la sección con el plano `(origen, normal)`. Lo que se conserva (lado `+normal`) no importa para la
/// sección: es la misma de los dos lados.
pub fn seccion_plano(m: &TriMeshData, origen: Vec3, normal: Vec3) -> Vec<[Vec3; 2]> {
    let n = normal.normalize_or_zero();
    if n == Vec3::ZERO { return Vec::new(); }
    let sub = los_que_cruzan(m, |t| {
        let d = t.map(|p| (p - origen).dot(n));
        d.iter().cloned().fold(f32::INFINITY, f32::min) <= SOBRE_CORTE_MM && d.iter().cloned().fold(f32::NEG_INFINITY, f32::max) >= -SOBRE_CORTE_MM
    });
    let r = clip_by_plane(&sub, origen, n, false);
    sobre(&r, |p| (p - origen).dot(n).abs() < SOBRE_CORTE_MM)
}

/// Los tramos de la sección con las caras de la caja `[min, max]` (lo de adentro se conserva).
pub fn seccion_caja(m: &TriMeshData, min: Vec3, max: Vec3) -> Vec<[Vec3; 2]> {
    let (mn, mx) = (min.min(max), min.max(max));
    let sub = los_que_cruzan(m, |t| {
        let (a, b) = (t[0].min(t[1]).min(t[2]), t[0].max(t[1]).max(t[2]));
        let toca = a.cmple(mx + SOBRE_CORTE_MM).all() && b.cmpge(mn - SOBRE_CORTE_MM).all();
        let adentro = a.cmpgt(mn + SOBRE_CORTE_MM).all() && b.cmplt(mx - SOBRE_CORTE_MM).all();
        toca && !adentro
    });
    let r = clip_by_box(&sub, mn, mx, false);
    sobre(&r, |p| {
        (p - mn).abs().min_element() < SOBRE_CORTE_MM || (p - mx).abs().min_element() < SOBRE_CORTE_MM
    })
}
