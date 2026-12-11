//! La chimenea del tornillo sobre un STL cerrado: `cargo run --release --example chimenea_stl -- <entrada.stl> <salida.stl>
//! ox oy oz dx dy dz radio_mm`. Imprime lo que dice `inspect_cam` antes y después (estanco, bordes, no-manifold).
use dentalcore_cad_geometria::geometry::connector::perforate_implant_screw_channel_watertight;
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;
use glam::Vec3;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let f = |i: usize| a[i].parse::<f32>().unwrap();
    let m = TriMeshData::load_stl(std::path::Path::new(&a[1])).unwrap();
    let c0 = m.weld_vertices_preserve_watertight(1e-5).inspect_cam();
    let p = perforate_implant_screw_channel_watertight(&m, Vec3::new(f(3), f(4), f(5)), Vec3::new(f(6), f(7), f(8)), f(9));
    let c1 = p.inspect_cam();
    println!("antes: estanco {} · bordes {} · no-manifold {} · plegadas {}", c0.watertight, c0.open_edges, c0.non_manifold_edges, c0.folded_edges);
    println!("después: estanco {} · bordes {} · no-manifold {} · plegadas {} · triángulos {}", c1.watertight, c1.open_edges, c1.non_manifold_edges, c1.folded_edges, p.indices.len());
    p.save_stl_binary(std::path::Path::new(&a[2])).unwrap();
    println!("volumen {:.3} → {:.3} mm³", c0.volume_mm3, c1.volume_mm3);
}
