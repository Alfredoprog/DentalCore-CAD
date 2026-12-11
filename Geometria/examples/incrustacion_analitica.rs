//! LA INCRUSTACIÓN DE APEX (v0.6.6) CONTRA UNA CAVIDAD DE VALOR CONOCIDO (prueba propia del CAD, GPL-3.0).
//!
//!   cargo run --release --example incrustacion_analitica
//!
//! La cavidad: el plano z = 0 con un pozo de piso plano a z = −1,5 hasta r = 1,8 y pared cónica hasta el borde r = 2,0
//! (7,6° de la vertical: expulsiva, se puede tallar e insertar). El diente sin tallar: el plano z = 0. Eje +Z,
//! espaciador 0,045, espacio en el margen 0,020, rampa 0,5, espesor mínimo 1,0.
//! 1. Sale estanca.
//! 2. La cara de afuera ES el diente sin tallar: z = 0 dentro del margen (no se le agrega ni se le saca).
//! 3. El intradós no se mete en la cavidad y en el piso queda a la distancia del espaciador (−1,5 + 0,045).
//! 4. El volumen es el del pozo menos la capa de cemento, ±5 %.
//!    Contraprueba: con espaciador 0,100 el intradós en el piso sube a −1,400 y el volumen baja.
use dentalcore_cad_geometria::core::case_manager::DesignParameters;
use dentalcore_cad_geometria::geometry::crown::CrownDesigner;
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;
use glam::Vec3;
use std::collections::HashMap;

const R_PISO: f32 = 1.8;
const R_BORDE: f32 = 2.0;
const HONDO: f32 = 1.5;

fn hondura(r: f32) -> f32 {
    if r <= R_PISO { HONDO } else if r >= R_BORDE { 0.0 } else { HONDO * (R_BORDE - r) / (R_BORDE - R_PISO) }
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

/// Volumen del pozo (sólido de revolución de la hondura), por anillos.
fn volumen_pozo() -> f32 {
    let n = 20000;
    (0..n).map(|k| {
        let r = R_BORDE * (k as f32 + 0.5) / n as f32;
        std::f32::consts::TAU * r * hondura(r) * R_BORDE / n as f32
    }).sum()
}

fn disenar(espaciador: f32) -> Result<TriMeshData, String> {
    let prep = plano(|x, y| -hondura((x * x + y * y).sqrt()), 6.0, 0.04);
    let diente = plano(|_, _| 0.0, 6.0, 0.2);
    let margen: Vec<Vec3> = (0..200).map(|k| {
        let t = std::f32::consts::TAU * k as f32 / 200.0;
        Vec3::new(R_BORDE * t.cos(), R_BORDE * t.sin(), 0.0)
    }).collect();
    let mut p = DesignParameters::default();
    p.process_type = "Inlay".to_string();
    p.cement_gap_mm = espaciador;
    p.marginal_gap_mm = 0.020;
    p.margin_ramp_width_mm = 0.5;
    p.min_thickness_mm = 1.0;
    p.drill_compensation_enabled = false;
    p.margin_bevel_mm = 0.0;
    p.lock_insertion_axis = true;
    p.auto_adapt_antagonist = false;
    CrownDesigner::generate_cavity_restoration_from_positioned_tooth(&prep, &margen, &diente, Vec3::Z, &p, None)
        .map(|(m, _)| m)
}

fn main() {
    let mut fallos = 0;
    let mut ok = |c: bool, msg: &str, extra: String| {
        println!("{} {msg}  → {extra}", if c { "OK   " } else { "FALLA" });
        if !c { fallos += 1; }
    };
    let m = match disenar(0.045) {
        Ok(m) => m,
        Err(e) => { println!("FALLA no diseñó: {e}"); std::process::exit(1); }
    };
    ok(estanca(&m), "1. sale estanca", format!("{} triángulos", m.indices.len()));
    let (lo, hi) = m.bounds();
    let next = m.is_external.iter().filter(|&&e| e).count();
    println!("     caja {lo:?} → {hi:?} · {} vértices, {next} externos", m.positions.len());

    let ext = m.is_external.len() == m.positions.len();
    let (mut arriba_max, mut n_arriba) = (0.0_f32, 0);
    let (mut adentro_max, mut piso) = (0.0_f32, Vec::new());
    for (i, q) in m.positions.iter().enumerate() {
        let r = (q.x * q.x + q.y * q.y).sqrt();
        let afuera = if ext { m.is_external[i] } else { q.z > -0.75 };
        if afuera {
            if r < R_BORDE - 0.3 { arriba_max = arriba_max.max(q.z.abs()); n_arriba += 1; }
        } else {
            // cuánto se mete en la cavidad (positivo = adentro de la pared o del piso)
            adentro_max = adentro_max.max(-hondura(r) - q.z);
            if r < R_PISO - 0.3 { piso.push(q.z); }
        }
    }
    ok(n_arriba > 0 && arriba_max < 0.05, "2. la cara de afuera es el diente sin tallar (z = 0)",
       format!("{n_arriba} vértices lejos del borde, |z| máx {arriba_max:.3} mm"));
    piso.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let med = piso.get(piso.len() / 2).copied().unwrap_or(f32::NAN);
    ok(adentro_max <= 0.005 && (med - (-HONDO + 0.045)).abs() < 0.01,
       "3. el intradós no se mete y en el piso queda al espaciador",
       format!("se mete hasta {:.3} mm · piso, mediana z = {med:.3} (esperado {:.3}, {} vértices)", adentro_max, -HONDO + 0.045, piso.len()));
    let v = volumen(&m).abs();
    let esperado = volumen_pozo() - std::f32::consts::PI * R_PISO * R_PISO * 0.045;
    ok((v - esperado).abs() / esperado < 0.05, "4. volumen = pozo − cemento, ±5 %",
       format!("{v:.2} mm³ contra {esperado:.2} ({:+.1} %)", 100.0 * (v - esperado) / esperado));

    match disenar(0.100) {
        Ok(m2) => {
            let mut piso2: Vec<f32> = m2.positions.iter().enumerate()
                .filter(|(i, q)| (q.x * q.x + q.y * q.y).sqrt() < R_PISO - 0.3
                    && if m2.is_external.len() == m2.positions.len() { !m2.is_external[*i] } else { q.z < -0.75 })
                .map(|(_, q)| q.z).collect();
            piso2.sort_by(|a, b| a.partial_cmp(b).unwrap());
            let med2 = piso2.get(piso2.len() / 2).copied().unwrap_or(f32::NAN);
            let v2 = volumen(&m2).abs();
            ok((med2 - (-HONDO + 0.100)).abs() < 0.01 && v2 < v,
               "contraprueba: con espaciador 0,100 el piso sube y el volumen baja",
               format!("piso z = {med2:.3} (esperado {:.3}) · volumen {v2:.2} < {v:.2}", -HONDO + 0.100));
        }
        Err(e) => ok(false, "contraprueba con espaciador 0,100", e),
    }
    println!("{fallos} fallos");
    std::process::exit(if fallos == 0 { 0 } else { 1 });
}
