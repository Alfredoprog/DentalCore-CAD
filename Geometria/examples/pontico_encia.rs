//! EL PÓNTICO SOBRE LA ENCÍA (código propio del CAD, GPL-3.0). Fase 5 (#2) de `docs/general-apex.md`.
//!
//!   cargo run --release --example pontico_encia -- <salida/> [<hueco.json>]
//!
//! `smart_adapt_pontic_to_gingiva` de Apex, contra lo que se sabe de antemano:
//!   1. un reborde ANALÍTICO: un cilindro de radio 4 mm acostado sobre x (la encía arriba es z = √(16 − y²)). El póntico
//!      46 de biblioteca, flotando 1 mm o metido 0,5 mm; se mide con la distancia exacta al cilindro.
//!   2. con `<hueco.json>` ({"encia", "centro", "eje", "arcada", "hueco_mm"}), un reborde REAL: el escaneo y el punto de
//!      la cresta en el medio del hueco (`centro`), el eje oclusal y la dirección de la arcada. Deja los pónticos antes y
//!      después; los mide `Motor/medir_pontico_encia.py` contra el escaneo.
//! Con la zona del póntico (`pontic_zones`: su centro, radio = medio hueco): sin ella Apex adapta también contra la
//! corona del vecino (medido en el reborde real: subía los flancos proximales 2 mm).
//! Separaciones: 0 (apoyado), −0,3 (comprime) y +0,3 (higiénico, separado), las tres dentro del rango de Apex (±0,6).
use dentalcore_cad_geometria::core::case_manager::DesignParameters;
use dentalcore_cad_geometria::core::library_manager::ToothLibraryManager;
use dentalcore_cad_geometria::geometry::crown::CrownDesigner;
use dentalcore_cad_geometria::geometry::mesh::{build_orthonormal_basis, TriMeshData};
use dentalcore_cad_geometria::geometry::smart_tools::SmartToolsEngine;
use glam::{Quat, Vec3};
use std::path::Path;

const SEPARACIONES: [f32; 3] = [0.0, -0.3, 0.3];

/// El póntico `fdi` con la base (su punto más bajo por `eje`) a `altura` del punto `cresta`, su MD sobre `arcada`
/// y del largo `hueco`.
fn pontico(fdi: i32, cresta: Vec3, eje: Vec3, arcada: Vec3, hueco: f32, altura: f32) -> TriMeshData {
    let p = DesignParameters { auto_adapt_antagonist: false, ..DesignParameters::default() };
    let (u, v, _) = build_orthonormal_basis(eje);
    let t = (arcada - eje * arcada.dot(eje)).normalize();
    let centro = cresta + eje * 3.0;
    let anillo: Vec<Vec3> = (0..32).map(|i| {
        let g = std::f32::consts::TAU * i as f32 / 32.0;
        centro + u * (hueco / 1.26 / 2.0 * g.cos()) + v * (4.0 * g.sin())
    }).collect();
    let lib = ToothLibraryManager::generate_procedural_tooth_crown(fdi);
    let mut m = CrownDesigner::place_library_tooth_world(&lib, &anillo, eje, &p, None, None);
    let giro = Quat::from_axis_angle(eje, u.cross(t).dot(eje).atan2(u.dot(t)));
    for q in m.positions.iter_mut() { *q = centro + giro * (*q - centro); }
    let base = m.positions.iter().map(|q| (*q - cresta).dot(eje)).fold(f32::INFINITY, f32::min);
    for q in m.positions.iter_mut() { *q += eje * (altura - base); }
    m.is_external = vec![true; m.positions.len()];
    m.compute_normals();
    m
}

fn cilindro(radio: f32, largo: f32) -> TriMeshData {
    let (na, nl) = (96usize, 60usize);
    let mut pos = Vec::new();
    for j in 0..=nl {
        let x = -largo / 2.0 + largo * j as f32 / nl as f32;
        for i in 0..na {
            let g = std::f32::consts::TAU * i as f32 / na as f32;
            pos.push(Vec3::new(x, radio * g.cos(), radio * g.sin()));
        }
    }
    let mut ind = Vec::new();
    for j in 0..nl {
        for i in 0..na {
            let (a, b) = ((j * na + i) as u32, (j * na + (i + 1) % na) as u32);
            let (c, d) = (a + na as u32, b + na as u32);
            ind.push([a, c, b]);
            ind.push([b, c, d]);
        }
    }
    let mut m = TriMeshData::new(pos, ind);
    m.compute_normals();
    m
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let salida = Path::new(&args[1]);
    let mut informe = serde_json::Map::new();

    // ══ 1. reborde analítico ══════════════════════════════════════════════════════════════════════════════════════════
    let r = 4.0_f32;
    let encia = cilindro(r, 30.0);
    let mut analitico = Vec::new();
    for altura in [1.0_f32, -0.5] {
        for s in SEPARACIONES {
            let antes = pontico(46, Vec3::new(0.0, 0.0, r), Vec3::Z, Vec3::X, 10.0, altura);
            let zona = [(Vec3::new(0.0, 0.0, r), 5.0)];
            let despues = SmartToolsEngine::smart_adapt_pontic_to_gingiva(&antes, &encia, Vec3::Z, s, Some(&zona));
            // distancia exacta al cilindro, por vértice (negativa = adentro de la encía)
            let d = |q: &Vec3| (q.y * q.y + q.z * q.z).sqrt() - r;
            let pen = despues.positions.iter().map(|q| (-d(q)).max(0.0)).fold(0.0_f32, f32::max);
            let pen_antes = antes.positions.iter().map(|q| (-d(q)).max(0.0)).fold(0.0_f32, f32::max);
            let base = despues.positions.iter().map(d).fold(f32::INFINITY, f32::min);
            // lo de arriba (más de 4 mm sobre la cresta) no se tiene que mover
            let arriba = antes.positions.iter().zip(&despues.positions).filter(|(a, _)| a.z > r + 4.0)
                .map(|(a, b)| a.distance(*b)).fold(0.0_f32, f32::max);
            println!("cilindro altura {altura:+.1} separación {s:+.1}: base a {base:+.3} mm de la encía · penetración {pen_antes:.3} → {pen:.3} · lo de arriba se movió {arriba:.4}");
            analitico.push(serde_json::json!({"altura_mm": altura, "separacion_mm": s, "base_mm": base,
                "penetracion_antes_mm": pen_antes, "penetracion_mm": pen, "arriba_movido_mm": arriba}));
        }
    }
    informe.insert("cilindro".into(), analitico.into());

    // ══ 2. reborde real ═══════════════════════════════════════════════════════════════════════════════════════════════
    if let Some(j) = args.get(2) {
        let h: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(j).unwrap()).unwrap();
        let v3 = |k: &str| { let a = h[k].as_array().unwrap(); Vec3::new(a[0].as_f64().unwrap() as f32, a[1].as_f64().unwrap() as f32, a[2].as_f64().unwrap() as f32) };
        let mut encia = TriMeshData::load_stl(Path::new(h["encia"].as_str().unwrap())).unwrap();
        encia.compute_normals();
        let (c, eje, arc, hueco) = (v3("centro"), v3("eje").normalize(), v3("arcada"), h["hueco_mm"].as_f64().unwrap() as f32);
        for altura in [1.0_f32, -0.5] {
            let antes = pontico(46, c, eje, arc, hueco, altura);
            let _ = antes.save_stl_binary(&salida.join(format!("real_h{altura:+.1}_antes.stl")));
            for s in SEPARACIONES {
                // la zona: el centro del póntico con radio = medio hueco (Apex: peso entero hasta 0,68 del radio, cero en
                // el borde). Sin zona, el rayo pega en la corona del VECINO y Apex la toma por encía: subía los flancos 2 mm
                let zona = [(c, hueco / 2.0)];
                let despues = SmartToolsEngine::smart_adapt_pontic_to_gingiva(&antes, &encia, eje, s, Some(&zona));
                let _ = despues.save_stl_binary(&salida.join(format!("real_h{altura:+.1}_s{s:+.1}.stl")));
            }
        }
        println!("reborde real: pónticos en {}", salida.display());
    }
    std::fs::write(salida.join("pontico_encia.json"), serde_json::to_string_pretty(&informe).unwrap()).unwrap();
}
