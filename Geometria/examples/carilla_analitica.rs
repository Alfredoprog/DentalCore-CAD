//! LA CÁSCARA DE CARILLA CONTRA UNA PREPARACIÓN DE VALOR CONOCIDO (código propio del CAD, GPL-3.0).
//!
//!   cargo run --release --example carilla_analitica
//!
//! La preparación: el plano z = 0 con una ventana circular de radio 3 hundida 0,5 mm, con chaflán de cuarto de círculo
//! de radio 0,5 que arranca en el borde (0 en r = 3, 0,5 a r = 2,5). El diente sin tallar: el plano z = 0. Eje +Z,
//! espaciador 0,045, espacio en el margen 0,020, rampa 1,0.
//! 1. Sale estanca y cierra en el margen (el anillo de r = 3, z = 0).
//! 2. La cara de afuera ES el diente sin tallar: z = 0 en cada vértice (la pieza pasa por el margen: no se corre).
//! 3. En el centro: intradós a z = −0,5 + 0,045 y espesor 0,455 exacto.
//! 4. El volumen es la integral de (hondura − cemento) sobre el disco, con los mismos perfiles.
//!    Contraprueba: con la pieza a z = +0,3 (no pasa por el margen) se corre 0,3 en el margen y nada a la rampa: sigue
//!    cerrando en z = 0, y en el centro el espesor es 0,755.
//!    Contraprueba: un margen en medialuna (no estrellado desde su centro) se niega.
//!    Contraprueba: una pieza que no llega hasta el margen se niega.
use dentalcore_cad_geometria::carilla::{generar, ParamCarilla};
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;
use glam::Vec3;
use std::collections::HashMap;

const R: f32 = 3.0;
const H: f32 = 0.5;

fn hondura(r: f32) -> f32 {
    let d = R - r;
    if d <= 0.0 { 0.0 } else if d >= H { H } else { (H * H - (H - d).powi(2)).max(0.0).sqrt() }
}

fn plano(z: impl Fn(f32, f32) -> f32, lado: f32, paso: f32) -> TriMeshData {
    let n = (2.0 * lado / paso) as usize;
    let mut v = Vec::new();
    for i in 0..=n {
        for j in 0..=n {
            let (x, y) = (-lado + i as f32 * paso, -lado + j as f32 * paso);
            v.push(Vec3::new(x, y, z(x, y)));
        }
    }
    let id = |i: usize, j: usize| (i * (n + 1) + j) as u32;
    let mut f = Vec::new();
    for i in 0..n {
        for j in 0..n {
            f.push([id(i, j), id(i + 1, j), id(i + 1, j + 1)]);
            f.push([id(i, j), id(i + 1, j + 1), id(i, j + 1)]);
        }
    }
    let mut m = TriMeshData::new(v, f);
    m.compute_normals();
    m
}

fn estanca(m: &TriMeshData) -> bool {
    let mut aristas: HashMap<(u32, u32), i32> = HashMap::new();
    for &[a, b, c] in &m.indices {
        for (u, v) in [(a, b), (b, c), (c, a)] {
            *aristas.entry((u, v)).or_default() += 1;
            *aristas.entry((v, u)).or_default() -= 1;
        }
    }
    aristas.values().all(|&x| x == 0)
}

fn volumen(m: &TriMeshData) -> f32 {
    m.indices.iter().map(|&[a, b, c]| {
        let (p, q, r) = (m.positions[a as usize], m.positions[b as usize], m.positions[c as usize]);
        p.dot(q.cross(r)) / 6.0
    }).sum()
}

fn main() {
    let prep = plano(|x, y| -hondura((x * x + y * y).sqrt()), 8.0, 0.05);
    let diente = plano(|_, _| 0.0, 8.0, 0.25);
    let margen: Vec<Vec3> = (0..200).map(|k| {
        let t = std::f32::consts::TAU * k as f32 / 200.0;
        Vec3::new(R * t.cos(), R * t.sin(), 0.0)
    }).collect();
    let p = ParamCarilla { espaciador_mm: 0.045, espacio_margen_mm: 0.020, rampa_mm: 1.0 };
    let mut fallos = 0;
    let mut ok = |c: bool, msg: &str, extra: String| {
        println!("{} {msg}  → {extra}", if c { "OK   " } else { "FALLA" });
        if !c { fallos += 1; }
    };

    let c = generar(&prep, &margen, &diente, Vec3::Z, &p).expect("la carilla analítica no salió");
    let m = &c.malla;
    ok(estanca(m), "1. estanca (cada arista una vez para cada lado)", format!("{} triángulos", m.indices.len()));
    let borde_max = m.positions.iter().enumerate().filter(|(i, _)| !m.is_external[*i])
        .map(|(_, q)| q.z.max(0.0)).fold(0.0f32, f32::max);
    let anillo = m.positions.iter().rev().take(144).map(|q| ((q.x * q.x + q.y * q.y).sqrt() - R).abs().max(q.z.abs())).fold(0.0f32, f32::max);
    ok(anillo < 2e-3, "   cierra en el margen: el anillo común está sobre r = 3, z = 0", format!("{anillo:.5} mm"));
    let afuera_max = m.positions.iter().enumerate().filter(|(i, _)| m.is_external[*i]).map(|(_, q)| q.z.abs()).fold(0.0f32, f32::max);
    ok(afuera_max < 1e-4, "2. la cara de afuera es el diente sin tallar (z = 0)", format!("{afuera_max:.6} mm"));
    let n_cara = (m.positions.len() - 144) / 2;
    let centro_adentro = m.positions[n_cara];
    ok((centro_adentro.z - (-H + 0.045)).abs() < 2e-3, "3. en el centro el intradós está a −0,5 + 0,045",
       format!("z = {:.4}", centro_adentro.z));
    ok((c.espesor_min_mm - (H - 0.045)).abs() < 3e-3, "   y el espesor lejos del margen es 0,455",
       format!("{:.4} mm en {} puntos · intradós nunca por fuera: {borde_max:.5}", c.espesor_min_mm, c.puntos_lejos_del_margen));
    // la integral, con los perfiles de la cáscara: el cemento va por la normal de la preparación; en lo plano es por Z
    let (mut v_esp, n) = (0.0f64, 3000);
    for k in 0..n {
        let r = R * (k as f32 + 0.5) / n as f32;
        let s = R - r;
        let w = { let t = (s / p.rampa_mm).clamp(0.0, 1.0); t * t * (3.0 - 2.0 * t) };
        let gap = p.espacio_margen_mm + (p.espaciador_mm - p.espacio_margen_mm) * w;
        let esp = (hondura(r) - gap).max(0.0);
        v_esp += (esp * std::f32::consts::TAU * r * R / n as f32) as f64;
    }
    let v = volumen(m);
    ok(((v as f64) - v_esp).abs() / v_esp < 0.015, "4. el volumen es la integral de (hondura − cemento) sobre el disco (±1,5 %: el cemento va por la normal y la integral lo cuenta por Z)",
       format!("{v:.3} contra {v_esp:.3} mm³ · cemento comido en {} puntos junto al margen", c.cemento_comido));

    let alta = plano(|_, _| 0.3, 8.0, 0.25);
    let c2 = generar(&prep, &margen, &alta, Vec3::Z, &p).expect("con la pieza alta no salió");
    let anillo2 = c2.malla.positions.iter().rev().take(144).map(|q| q.z.abs()).fold(0.0f32, f32::max);
    ok((c2.correccion_margen_max_mm - 0.3).abs() < 2e-3 && anillo2 < 1e-4 && (c2.espesor_min_mm - (H + 0.3 - 0.045)).abs() < 3e-3,
       "   contraprueba: la pieza a z = +0,3 se corre 0,3 en el margen, cierra en z = 0 y en el centro mide 0,755",
       format!("corrida {:.4} · anillo {anillo2:.5} · espesor {:.4}", c2.correccion_margen_max_mm, c2.espesor_min_mm));

    let luna: Vec<Vec3> = (0..200).map(|k| {
        let t = std::f32::consts::TAU * k as f32 / 200.0;
        let r = if t < std::f32::consts::PI { R } else { 0.6 * R };
        Vec3::new(r * t.cos(), r * t.sin() * if t < std::f32::consts::PI { 1.0 } else { -1.0 }, 0.0)
    }).collect();
    let e = generar(&prep, &luna, &diente, Vec3::Z, &p).err().unwrap_or_default();
    ok(e.contains("estrellado"), "   contraprueba: un margen en medialuna se niega", e.clone());
    let chica = plano(|_, _| 0.0, 2.0, 0.25);
    let e = generar(&prep, &margen, &chica, Vec3::Z, &p).err().unwrap_or_default();
    ok(e.contains("no cubre"), "   contraprueba: una pieza que no llega al margen se niega", e.clone());

    println!("\n{}", if fallos == 0 { "TODO EN VERDE".to_string() } else { format!("{fallos} FALLAS") });
    std::process::exit(if fallos == 0 { 0 } else { 1 });
}
