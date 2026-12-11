//! Diagnóstico: corre `relax_folded_seams` sobre un STL fusionado y cuenta las aristas plegadas antes y después.
//! `cargo run --release --example relajar_stl -- <puente.stl> [pasadas]`
use dentalcore_cad_geometria::geometry::connector::relax_folded_seams;
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let mut m = TriMeshData::load_stl(std::path::Path::new(&a[1])).unwrap();
    let pas: usize = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(8);
    let n0 = m.positions.len();
    m = m.weld_vertices_preserve_watertight(1e-5).compact_unreferenced_vertices();
    println!("vértices {} → soldados {} · externos marcados {}", n0, m.positions.len(), m.is_external.len());
    let c0 = m.inspect_cam();
    relax_folded_seams(&mut m, pas);
    let c1 = m.inspect_cam();
    println!("plegadas {} → {} · estanco {} → {}", c0.folded_edges, c1.folded_edges, c0.watertight, c1.watertight);
    use std::sync::atomic::Ordering::Relaxed;
    use dentalcore_cad_geometria::geometry::connector::{PLEGADAS_CON_INTRADOS, PLEGADAS_TRAS_RELAJAR};
    println!("según relax: quedan {} · tocan el intradós {}", PLEGADAS_TRAS_RELAJAR.load(Relaxed), PLEGADAS_CON_INTRADOS.load(Relaxed));
}
