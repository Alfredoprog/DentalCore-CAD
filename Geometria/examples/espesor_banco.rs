//! EL ESPESOR MÍNIMO DE APEX CONTRA EL BANCO (código propio del CAD, GPL-3.0). Fase 3 de `docs/general-apex.md`.
//!
//!   cargo run --release --example espesor_banco -- <banco/casos> <salida de corona_banco/> --solo 011_16,012_21
//!
//! El flujo del diseño desde la fase 3: NUESTRA corona ajustada a contacto justo (`ajustada_nuestra.stl`, de
//! `Motor/exportar_colocacion_banco.py` con AJUSTADA=1) → la cáscara de Apex con la arcada como muñón y SIN antagonista
//! (la oclusión ya está hecha) → `smart_enforce_min_thickness`. Mide, lejos del margen (a más de 1,5 mm de la curva:
//! rampa + 0,5, donde el espesor es ~0 por construcción), el espesor de lo externo al intradós antes y después, y
//! cuánto se movió el intradós (tiene que ser 0: el cemento no se toca). Espesor mínimo 0,6 mm (el de Apex por
//! defecto, sólo para medir). Deja `esp_{cascara,reforzada}.stl` y `espesor.json`; la oclusión después del refuerzo la
//! mide `Motor/medir_espesor_apex.py`.
use dentalcore_cad_geometria::core::case_manager::DesignParameters;
use dentalcore_cad_geometria::geometry::crown::CrownDesigner;
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;
use dentalcore_cad_geometria::geometry::sculpt::PointSpatialGrid;
use dentalcore_cad_geometria::geometry::smart_tools::SmartToolsEngine;
use glam::{Mat4, Vec3, Vec4};
use std::path::Path;

fn marco(v: &serde_json::Value) -> Mat4 {
    let f: Vec<f32> = v["marco_mundo_a_pieza"].as_array().unwrap().iter()
        .flat_map(|r| r.as_array().unwrap().iter().map(|x| x.as_f64().unwrap() as f32)).collect();
    Mat4::from_cols_array(&[f[0], f[4], f[8], f[12], f[1], f[5], f[9], f[13], f[2], f[6], f[10], f[14], f[3], f[7], f[11], f[15]])
}
fn en_marco(m: &Mat4, p: Vec3) -> Vec3 { (*m * Vec4::new(p.x, p.y, p.z, 1.0)).truncate() }

/// Espesor de lo externo lejos del margen: mínimo, p1, p5 y cuántos vértices quedan por debajo de `min`.
fn espesor(c: &TriMeshData, margen: &PointSpatialGrid, min: f32) -> serde_json::Value {
    let int: Vec<Vec3> = c.positions.iter().zip(&c.is_external).filter(|(_, &e)| !e).map(|(p, _)| *p).collect();
    if int.is_empty() || c.is_external.len() != c.positions.len() { return serde_json::json!(null); }
    let g = PointSpatialGrid::from_points(&int, 0.65);
    let mut d: Vec<f32> = c.positions.iter().zip(&c.is_external)
        .filter(|(p, &e)| e && margen.nearest(**p).0 > 1.5).map(|(p, _)| g.nearest(*p).0).collect();
    if d.is_empty() { return serde_json::json!(null); }
    d.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let bajo = d.iter().filter(|&&x| x < min - 0.01).count();
    serde_json::json!({"min_mm": d[0], "p1_mm": d[d.len() / 100], "p5_mm": d[d.len() / 20], "bajo_minimo": bajo, "n": d.len()})
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let (casos, salida) = (Path::new(&args[1]), Path::new(&args[2]));
    let solo: Vec<String> = args.iter().position(|a| a == "--solo").map(|i| args[i + 1].split(',').map(String::from).collect()).unwrap_or_default();
    let mut p = DesignParameters::default();
    p.auto_adapt_antagonist = false;
    let min = p.min_thickness_mm;
    let mut resumen = serde_json::Map::new();
    for n in &solo {
        let dir = casos.join(n);
        let out = salida.join(n);
        let ajustada = out.join("ajustada_nuestra.stl");
        if !ajustada.exists() { eprintln!("{n}: sin ajustada_nuestra.stl"); continue; }
        let v: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(dir.join("verdad.json")).unwrap()).unwrap();
        let m = marco(&v);
        let margen: Vec<Vec3> = v["margen_mm"].as_array().unwrap().iter().map(|q| {
            let a = q.as_array().unwrap();
            en_marco(&m, Vec3::new(a[0].as_f64().unwrap() as f32, a[1].as_f64().unwrap() as f32, a[2].as_f64().unwrap() as f32))
        }).collect();
        let mut arcada = TriMeshData::load_stl(&dir.join("arcada_preparada.stl")).unwrap();
        for q in arcada.positions.iter_mut() { *q = en_marco(&m, *q); }
        arcada.compute_normals();
        let mut pos = TriMeshData::load_stl(&ajustada).unwrap();
        pos.compute_normals();
        let g_m = PointSpatialGrid::from_points(&margen, 0.65);
        let mut caso = serde_json::Map::new();
        match CrownDesigner::generate_crown_from_positioned_tooth(&arcada, &margen, &pos, Vec3::Z, &p, None) {
            Ok((c, _)) => {
                let r = SmartToolsEngine::smart_enforce_min_thickness(&c, min);
                let intrados_movido = c.positions.iter().zip(&r.positions).zip(&c.is_external)
                    .filter(|(_, &e)| !e).map(|((a, b), _)| a.distance(*b)).fold(0.0_f32, f32::max);
                let externo_movido = c.positions.iter().zip(&r.positions).zip(&c.is_external)
                    .filter(|(_, &e)| e).map(|((a, b), _)| a.distance(*b)).fold(0.0_f32, f32::max);
                let _ = c.save_stl_binary(&out.join("esp_cascara.stl"));
                let _ = r.save_stl_binary(&out.join("esp_reforzada.stl"));
                caso.insert("cascara".into(), espesor(&c, &g_m, min));
                caso.insert("reforzada".into(), espesor(&r, &g_m, min));
                caso.insert("intrados_movido_mm".into(), serde_json::json!(intrados_movido));
                caso.insert("externo_movido_max_mm".into(), serde_json::json!(externo_movido));
            }
            Err(e) => { caso.insert("error".into(), serde_json::json!(e)); }
        }
        eprintln!("{n}: listo");
        resumen.insert(n.clone(), serde_json::Value::Object(caso));
    }
    std::fs::write(salida.join("espesor.json"), serde_json::to_string_pretty(&serde_json::Value::Object(resumen)).unwrap()).unwrap();
}
