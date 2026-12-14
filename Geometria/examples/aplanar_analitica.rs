//! El pincel «Aplanar» contra una forma de valor conocido: una losa z = 0 (40 × 40 mm, paso 0,25) con una loma
//! gaussiana de 1 mm de alto y σ 1 mm en el centro. Aplanar con radio 3 tiene que bajar la loma hasta el plano medio
//! del pincel sin pasarlo ni tocar lo que queda fuera del radio. Contrapruebas: con fuerza 0 no cambia nada, y
//! «Agregar» en el mismo lugar sube en vez de bajar.
//! `cargo run --release --example aplanar_analitica`
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;
use dentalcore_cad_geometria::geometry::sculpt::{CrownSculptor, SculptMode};
use glam::Vec3;

fn losa() -> TriMeshData {
    let n = 161usize;
    let paso = 0.25f32;
    let mut p = Vec::with_capacity(n * n);
    for i in 0..n {
        for j in 0..n {
            let x = -20.0 + i as f32 * paso;
            let y = -20.0 + j as f32 * paso;
            p.push(Vec3::new(x, y, (-(x * x + y * y) / 2.0).exp()));
        }
    }
    let mut t = Vec::new();
    for i in 0..n - 1 {
        for j in 0..n - 1 {
            let a = (i * n + j) as u32;
            let b = a + n as u32;
            t.push([a, b, b + 1]);
            t.push([a, b + 1, a + 1]);
        }
    }
    let mut m = TriMeshData::new(p, t);
    m.compute_normals();
    m
}

fn pinceladas(m: &mut TriMeshData, modo: SculptMode, fuerza: f32, veces: usize) {
    for _ in 0..veces {
        let cache = CrownSculptor::prepare_sculpt_cache(m);
        CrownSculptor::apply_brush_stroke_cached(m, Vec3::new(0.0, 0.0, 0.5), modo, 3.0, fuerza, 0.5, &cache);
        m.compute_normals();
    }
}

fn main() {
    let mut fallos = 0;
    let mut ok = |c: bool, que: &str, det: String| {
        println!("{} {}  → {}", if c { "OK   " } else { "FALLA" }, que, det);
        if !c { fallos += 1; }
    };
    let m0 = losa();
    let alto = |m: &TriMeshData| m.positions.iter().map(|p| p.z).fold(f32::MIN, f32::max);

    let mut m = m0.clone();
    pinceladas(&mut m, SculptMode::Flatten, 0.3, 40);
    // dentro del radio útil (r < 1,5) lo que queda es casi un plano: la dispersión de z
    let dentro: Vec<f32> = m.positions.iter().filter(|p| p.x.hypot(p.y) < 1.5).map(|p| p.z).collect();
    let (zmin, zmax) = dentro.iter().fold((f32::MAX, f32::MIN), |(a, b), &z| (a.min(z), b.max(z)));
    ok(alto(&m) < 0.6 && zmax - zmin < 0.12, "aplanar baja la loma de 1 mm a un plano dentro del pincel",
       format!("alto {:.3} · dispersión z en r < 1,5: {:.3}", alto(&m), zmax - zmin));
    ok(zmin > -1e-3, "aplanar no pasa el plano: nada queda por debajo de la losa", format!("z mín {:.4}", zmin));
    let fuera = m.positions.iter().zip(&m0.positions).filter(|(_, q)| q.x.hypot(q.y) > 3.0)
        .map(|(p, q)| p.distance(*q)).fold(0.0f32, f32::max);
    ok(fuera < 1e-6, "fuera del radio no se mueve nada", format!("{:.2e} mm", fuera));

    let mut m = m0.clone();
    pinceladas(&mut m, SculptMode::Flatten, 0.0, 5);
    let mov = m.positions.iter().zip(&m0.positions).map(|(p, q)| p.distance(*q)).fold(0.0f32, f32::max);
    ok(mov < 1e-6, "contraprueba: con fuerza 0 no cambia nada", format!("{:.2e} mm", mov));

    let mut m = m0.clone();
    pinceladas(&mut m, SculptMode::Add, 0.3, 5);
    ok(alto(&m) > 1.0 + 0.5, "contraprueba: «Agregar» en el mismo lugar sube la loma", format!("alto {:.3}", alto(&m)));

    println!("{}", if fallos == 0 { "TODO OK".to_string() } else { format!("{} FALLAS", fallos) });
    std::process::exit(if fallos == 0 { 0 } else { 1 });
}
