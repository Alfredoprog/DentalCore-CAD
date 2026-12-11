//! LA INSPECCIÓN CONTRA FORMAS DE VALOR CONOCIDO (código propio del CAD, GPL-3.0). Fase 7 (#13) de `docs/general-apex.md`.
//!
//!   cargo run --release --example inspeccion_analitica
//!
//! 1. espesor: cáscara esférica r 5 / r 4 → 1,000 mm en cada vértice. Contraprueba: la esfera r 5 sola (sin pared de
//!    adentro) es un sólido: su "pared" es el diámetro, 10 mm. Contraprueba: un casquete ABIERTO (una sola superficie, sin
//!    pared enfrente) no tiene espesor que medir → todo NaN, nada inventado.
//! 2. socavado: tronco de cono de 6° por lado. Afinándose hacia oclusal → +6° (expulsivo); ensanchándose → −6° (socavado).
//! 3. distancia: esfera r 5 contra el plano z = 7 → 7 − z exacto en cada vértice.
//! 4. corte (#14): esfera r 5 y un plano oblicuo a 2 mm del centro → un solo lazo cerrado de radio √21 = 4,583, largo
//!    2π·√21. Contraprueba: el plano a 6 mm no toca nada → 0 tramos. Contraprueba: un casquete abierto (z > 1) cortado
//!    en z = 3 tiene DOS bordes después del recorte (el suyo en z ≈ 1 y el del corte); la sección es sólo el de z = 3.
//!    Caja [−3, 3]³: cada punto sobre una cara y a 5 del centro; caja [−6, 6]³ → 0 tramos.
use dentalcore_cad_geometria::corte::{seccion_caja, seccion_plano};
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;
use dentalcore_cad_geometria::geometry::mesh_ops::compute_undercut_angles_deg;
use glam::Vec3;

fn esfera(r: f32, adentro: bool) -> TriMeshData {
    let (nu, nv) = (96usize, 48usize);
    let mut pos = vec![Vec3::new(0.0, 0.0, r)];
    for j in 1..nv {
        let t = std::f32::consts::PI * j as f32 / nv as f32;
        for i in 0..nu {
            let g = std::f32::consts::TAU * i as f32 / nu as f32;
            pos.push(Vec3::new(r * t.sin() * g.cos(), r * t.sin() * g.sin(), r * t.cos()));
        }
    }
    pos.push(Vec3::new(0.0, 0.0, -r));
    let sur = (pos.len() - 1) as u32;
    let anillo = |j: usize, i: usize| (1 + j * nu + i % nu) as u32;
    let mut ind = Vec::new();
    for i in 0..nu { ind.push([0, anillo(0, i), anillo(0, i + 1)]); }
    for j in 0..nv - 2 {
        for i in 0..nu {
            let (a, b, c, d) = (anillo(j, i), anillo(j, i + 1), anillo(j + 1, i), anillo(j + 1, i + 1));
            ind.push([a, c, b]);
            ind.push([b, c, d]);
        }
    }
    for i in 0..nu { ind.push([sur, anillo(nv - 2, i + 1), anillo(nv - 2, i)]); }
    if adentro { for t in ind.iter_mut() { t.swap(1, 2); } }
    let mut m = TriMeshData::new(pos, ind);
    m.compute_normals();
    m
}

fn unir(a: &TriMeshData, b: &TriMeshData) -> TriMeshData {
    let n = a.positions.len() as u32;
    let pos = a.positions.iter().chain(&b.positions).copied().collect();
    let ind = a.indices.iter().copied().chain(b.indices.iter().map(|t| [t[0] + n, t[1] + n, t[2] + n])).collect();
    let mut m = TriMeshData::new(pos, ind);
    m.compute_normals();
    m
}

/// Tronco de cono cerrado, eje z de 0 a 6: radio abajo `r0`, arriba `r1`.
fn tronco(r0: f32, r1: f32) -> (TriMeshData, Vec<bool>) {
    let (na, nl) = (96usize, 30usize);
    let mut pos = Vec::new();
    let mut lateral = Vec::new();
    for j in 0..=nl {
        let z = 6.0 * j as f32 / nl as f32;
        let r = r0 + (r1 - r0) * j as f32 / nl as f32;
        for i in 0..na {
            let g = std::f32::consts::TAU * i as f32 / na as f32;
            pos.push(Vec3::new(r * g.cos(), r * g.sin(), z));
            lateral.push(j > 2 && j < nl - 2); // lejos de las tapas: la normal no se mezcla con la de la tapa
        }
    }
    let mut ind = Vec::new();
    for j in 0..nl {
        for i in 0..na {
            let (a, b) = ((j * na + i) as u32, (j * na + (i + 1) % na) as u32);
            let (c, d) = (a + na as u32, b + na as u32);
            ind.push([a, b, c]);
            ind.push([b, d, c]);
        }
    }
    let (abajo, arriba) = (pos.len() as u32, pos.len() as u32 + 1);
    pos.push(Vec3::ZERO);
    pos.push(Vec3::new(0.0, 0.0, 6.0));
    lateral.extend([false, false]);
    for i in 0..na {
        let (a, b) = (i as u32, ((i + 1) % na) as u32);
        ind.push([abajo, b, a]);
        let (c, d) = ((nl * na + i) as u32, (nl * na + (i + 1) % na) as u32);
        ind.push([arriba, c, d]);
    }
    let mut m = TriMeshData::new(pos, ind);
    m.compute_normals();
    (m, lateral)
}

fn main() {
    // ══ 1. espesor ══
    let mut cascara = unir(&esfera(5.0, false), &esfera(4.0, true));
    let (mn, med, mx) = cascara.compute_self_wall_thickness();
    let nan = cascara.thickness_mm.iter().filter(|v| v.is_nan()).count();
    let err = cascara.thickness_mm.iter().filter(|v| v.is_finite()).map(|v| (v - 1.0).abs()).fold(0.0_f32, f32::max);
    println!("espesor cáscara r5/r4 (1,000): mín {mn:.4} medio {med:.4} máx {mx:.4} · error máx {err:.4} mm · sin dato {nan} de {}", cascara.positions.len());
    let mut sola = esfera(5.0, false);
    sola.compute_self_wall_thickness();
    let d = sola.thickness_mm.iter().filter(|v| v.is_finite()).map(|v| (v - 10.0).abs()).fold(0.0_f32, f32::max);
    println!("esfera maciza r5 (10,000, el diámetro): error máx {d:.4} mm");
    // el casquete: los vértices de la esfera con z > 1 (sin el resto, abierto)
    let b = esfera(5.0, false);
    let dentro: Vec<bool> = b.positions.iter().map(|p| p.z > 1.0).collect();
    let mut nuevo = vec![u32::MAX; b.positions.len()];
    let mut pos = Vec::new();
    for (i, p) in b.positions.iter().enumerate() { if dentro[i] { nuevo[i] = pos.len() as u32; pos.push(*p); } }
    let ind = b.indices.iter().filter(|t| t.iter().all(|&k| dentro[k as usize])).map(|t| [nuevo[t[0] as usize], nuevo[t[1] as usize], nuevo[t[2] as usize]]).collect();
    let mut casquete = TriMeshData::new(pos, ind);
    casquete.compute_normals();
    casquete.compute_self_wall_thickness();
    let nan_c = casquete.thickness_mm.iter().filter(|v| v.is_nan()).count();
    println!("contraprueba casquete abierto: sin dato {nan_c} de {} (tienen que ser todos)", casquete.positions.len());

    // ══ 2. socavado ══
    let alfa = 6.0_f32.to_radians();
    for (nombre, r0, r1, esperado) in [("se afina hacia oclusal", 4.0, 4.0 - 6.0 * alfa.tan(), 6.0_f32), ("se ensancha", 4.0, 4.0 + 6.0 * alfa.tan(), -6.0)] {
        let (m, lat) = tronco(r0, r1);
        let a = compute_undercut_angles_deg(&m, Vec3::Z);
        let v: Vec<f32> = a.iter().zip(&lat).filter(|(_, l)| **l).map(|(x, _)| *x).collect();
        let e = v.iter().map(|x| (x - esperado).abs()).fold(0.0_f32, f32::max);
        println!("socavado, tronco que {nombre} (esperado {esperado:+.1}°): {:+.3}° … {:+.3}° · error máx {e:.3}°",
            v.iter().cloned().fold(f32::INFINITY, f32::min), v.iter().cloned().fold(f32::NEG_INFINITY, f32::max));
    }

    // ══ 3. distancia ══
    let mut bola = esfera(5.0, false);
    let plano = TriMeshData::new(
        vec![Vec3::new(-30.0, -30.0, 7.0), Vec3::new(30.0, -30.0, 7.0), Vec3::new(30.0, 30.0, 7.0), Vec3::new(-30.0, 30.0, 7.0)],
        vec![[0, 1, 2], [0, 2, 3]]);
    bola.compute_distance_to_mesh(&plano, true);
    let e = bola.positions.iter().zip(&bola.occlusal_clearance_mm).map(|(p, d)| (d - (7.0 - p.z)).abs()).fold(0.0_f32, f32::max);
    let dmin = bola.occlusal_clearance_mm.iter().cloned().fold(f32::INFINITY, f32::min);
    println!("distancia esfera r5 al plano z=7: mínima {dmin:.4} (2,000) · error máx contra 7 − z {e:.5} mm");

    // ══ 4. corte ══
    let bola = esfera(5.0, false);
    let n = Vec3::new(1.0, 1.0, 1.0).normalize();
    let tr = seccion_plano(&bola, n * 2.0, n);
    let r_esp = 21.0_f32.sqrt();
    let er = tr.iter().flatten().map(|p| ((*p - n * 2.0).length() - r_esp).abs()).fold(0.0_f32, f32::max);
    let ed = tr.iter().flatten().map(|p| ((*p - n * 2.0).dot(n)).abs()).fold(0.0_f32, f32::max);
    let largo: f32 = tr.iter().map(|[a, b]| (*b - *a).length()).sum();
    // cerrado: cada punto es extremo de exactamente dos tramos
    let mut grado: std::collections::HashMap<[i64; 3], u32> = std::collections::HashMap::new();
    for p in tr.iter().flatten() { *grado.entry([(p.x * 1e4) as i64, (p.y * 1e4) as i64, (p.z * 1e4) as i64]).or_insert(0) += 1; }
    let abiertos = grado.values().filter(|&&g| g != 2).count();
    println!("corte esfera r5, plano oblicuo a 2 mm (radio {r_esp:.3}, largo {:.3}): {} tramos · error de radio máx {er:.4} mm · fuera del plano {ed:.5} mm · largo {largo:.3} · puntos sin cerrar {abiertos}",
        std::f32::consts::TAU * r_esp, tr.len());
    println!("contraprueba plano a 6 mm: {} tramos (tienen que ser 0)", seccion_plano(&bola, n * 6.0, n).len());
    let dentro: Vec<bool> = bola.positions.iter().map(|p| p.z > 1.0).collect();
    let mut nuevo = vec![u32::MAX; bola.positions.len()];
    let mut pos = Vec::new();
    for (i, p) in bola.positions.iter().enumerate() { if dentro[i] { nuevo[i] = pos.len() as u32; pos.push(*p); } }
    let ind = bola.indices.iter().filter(|t| t.iter().all(|&k| dentro[k as usize])).map(|t| [nuevo[t[0] as usize], nuevo[t[1] as usize], nuevo[t[2] as usize]]).collect();
    let casq = TriMeshData::new(pos, ind);
    for (nombre, nz) in [("arriba", 1.0_f32), ("abajo, con el borde del casquete", -1.0)] {
        let t = seccion_plano(&casq, Vec3::new(0.0, 0.0, 3.0), Vec3::new(0.0, 0.0, nz));
        let ez = t.iter().flatten().map(|p| (p.z - 3.0).abs()).fold(0.0_f32, f32::max);
        let er = t.iter().flatten().map(|p| (Vec3::new(p.x, p.y, 0.0).length() - 4.0).abs()).fold(0.0_f32, f32::max);
        println!("contraprueba casquete abierto cortado en z=3 conservando {nombre}: {} tramos · fuera de z=3 {ez:.5} · error de radio (4) {er:.4}", t.len());
    }
    let tc = seccion_caja(&bola, Vec3::splat(-3.0), Vec3::splat(3.0));
    let ec = tc.iter().flatten().map(|p| (p.length() - 5.0).abs()).fold(0.0_f32, f32::max);
    let fc = tc.iter().flatten().map(|p| (p.abs().max_element() - 3.0).abs()).fold(0.0_f32, f32::max);
    println!("corte esfera r5, caja [-3,3]³: {} tramos · error contra r5 {ec:.4} · fuera de una cara {fc:.5}", tc.len());
    println!("contraprueba caja [-6,6]³: {} tramos (tienen que ser 0)", seccion_caja(&bola, Vec3::splat(-6.0), Vec3::splat(6.0)).len());
}
